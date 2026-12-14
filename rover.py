"""4WD rover controlled over Bluetooth, with an autonomous obstacle-avoidance mode.

Run on the Raspberry Pi with:  python3 rover.py

Manual Bluetooth commands take priority. When no command arrives for IDLE_TIMEOUT_S seconds the
rover starts driving by itself, and any new command pauses the autonomous mode again.
"""

import logging
import random
import threading
import time

from bluetooth_control import serve
from config import (
    AUTONOMOUS_CYCLE_PAUSE_S,
    AUTONOMOUS_POLL_S,
    AUTONOMOUS_TURN_S,
    BT_MOVE_S,
    BT_STOP_S,
    BT_TURN_S,
    IDLE_TIMEOUT_S,
    MAX_REVERSE_STEPS,
    MIN_REAR_CLEARANCE_CM,
    MOVE_MODERATE_S,
    MOVE_OPEN_SPACE_S,
    OBSTACLE_THRESHOLD_CM,
    REVERSE_PAUSE_S,
    REVERSE_STEP_S,
    SCAN_ANGLES,
    SERVO_CENTER_ANGLE,
    SPEED_NORMAL,
    SPEED_OPEN_SPACE,
    SPEED_REVERSE,
    SPEED_SLOW,
    SPEED_TURN,
)
from hardware import Drivetrain, FrontSensor, RearSonar, Servo, init_gpio, release_gpio
from navigation import (
    MOVE_MODERATE,
    MOVE_OPEN_SPACE,
    MOVE_REVERSE,
    MOVE_TURN_LEFT,
    MOVE_TURN_RIGHT,
    plan_move,
)

logger = logging.getLogger(__name__)

MANUAL_COMMANDS = ("F", "B", "L", "R", "S")
WARNING_INTERVAL_S = 5.0   # Minimum time between two identical warnings


class Rover:
    """Coordinates the manual (Bluetooth) and autonomous modes on one drivetrain.

    A lock guarantees that only one mode moves the motors at a time, and the autonomous mode
    checks before every maneuver that no manual command has arrived in the meantime.
    """

    def __init__(self, drivetrain, servo, front_sensor, rear_sonar, *,
                 clock=time.monotonic, sleep=time.sleep, rng=None):
        self._drivetrain = drivetrain
        self._servo = servo
        self._front = front_sensor
        self._rear = rear_sonar
        self._clock = clock
        self._sleep = sleep
        self._rng = rng or random.Random()

        self._lock = threading.Lock()
        self._last_command_at = clock()
        self._stop_requested = threading.Event()
        self._last_warning_at = {}

    # ---------------------------------------------------------------- manual mode
    def manual_command(self, command):
        """Run one Bluetooth command (F, B, L, R or S). Returns False for an unknown command."""
        command = command.upper()
        if command not in MANUAL_COMMANDS:
            logger.warning("Unknown command ignored: %r", command)
            return False

        logger.info("Command received: %s", command)
        self._last_command_at = self._clock()   # pauses the autonomous mode

        with self._lock:
            try:
                if command == "F":
                    self._drivetrain.forward(SPEED_NORMAL)
                    self._sleep(BT_MOVE_S)
                elif command == "B":
                    self._drivetrain.backward(SPEED_NORMAL)
                    self._sleep(BT_MOVE_S)
                elif command == "L":
                    self._drivetrain.turn_left(SPEED_TURN)
                    self._sleep(BT_TURN_S)
                elif command == "R":
                    self._drivetrain.turn_right(SPEED_TURN)
                    self._sleep(BT_TURN_S)
                else:   # "S"
                    self._drivetrain.stop()
                    self._sleep(BT_STOP_S)
            finally:
                self._drivetrain.stop()
        return True

    # ------------------------------------------------------------ autonomous mode
    def autonomous_allowed(self):
        """True once no manual command has arrived for IDLE_TIMEOUT_S seconds."""
        return self._clock() - self._last_command_at > IDLE_TIMEOUT_S

    def request_stop(self):
        """Ask run_autonomous() to return after the current step."""
        self._stop_requested.set()

    def run_autonomous(self):
        while not self._stop_requested.is_set():
            self.autonomous_step()

    def autonomous_step(self):
        """Run one iteration of the autonomous mode and return what happened.

        Returns ``"waiting"`` (a manual command is recent), ``"sensor_unavailable"``,
        ``"sensor_error"``, ``"interrupted"`` or the name of the move that was executed.
        """
        if not self.autonomous_allowed():
            self._sleep(AUTONOMOUS_POLL_S)
            return "waiting"

        if not self._front.available:
            self._warn("front-unavailable", "Front distance sensor unavailable: the rover stays "
                       "stopped in autonomous mode (Bluetooth control still works).")
            self._stop_if_autonomous()
            self._sleep(AUTONOMOUS_POLL_S)
            return "sensor_unavailable"

        logger.info("Autonomous mode active")
        distances = self._scan()
        if distances is None:
            self._stop_if_autonomous()
            self._sleep(AUTONOMOUS_POLL_S)
            return "sensor_error"

        move, angle = plan_move(distances)
        if move == MOVE_OPEN_SPACE:
            logger.info("Forward: open space")
            done = self._run_motion(self._drivetrain.forward, SPEED_OPEN_SPACE, MOVE_OPEN_SPACE_S)
        elif move == MOVE_MODERATE:
            logger.info("Forward, slowly: moderate space")
            done = self._run_motion(self._drivetrain.forward, SPEED_SLOW, MOVE_MODERATE_S)
        elif move == MOVE_TURN_LEFT:
            logger.info("Turning left (angle %s)", angle)
            done = self._run_motion(self._drivetrain.turn_left, SPEED_TURN, AUTONOMOUS_TURN_S)
        elif move == MOVE_TURN_RIGHT:
            logger.info("Turning right (angle %s)", angle)
            done = self._run_motion(self._drivetrain.turn_right, SPEED_TURN, AUTONOMOUS_TURN_S)
        else:
            assert move == MOVE_REVERSE
            logger.info("No clear path: reversing")
            outcome = self._reverse_and_turn()
            if outcome != MOVE_REVERSE:
                self._sleep(AUTONOMOUS_POLL_S)
                return outcome
            done = True

        self._sleep(AUTONOMOUS_CYCLE_PAUSE_S)
        return move if done else "interrupted"

    def _scan(self):
        """Read the front distance at every scan angle, then center the servo.

        Returns ``{angle: distance_cm}``, or ``None`` if any reading failed.
        """
        distances = {}
        for angle in SCAN_ANGLES:
            self._servo.move_to(angle)
            distance = self._front.read_cm()
            if distance is None:
                self._warn("scan-failed", f"Front sensor gave no reading at {angle} degrees: "
                           "autonomous mode stopped for this cycle.")
                distances = None
                break
            distances[angle] = distance
            logger.info("  Angle %d deg -> %.1f cm", angle, distance)
            self._sleep(AUTONOMOUS_POLL_S)

        # Face forward again so later front readings (for example while reversing) look ahead.
        self._servo.move_to(SERVO_CENTER_ANGLE)
        return distances

    def _reverse_and_turn(self):
        """Back up in short steps while the way ahead stays blocked, then turn in place.

        Returns MOVE_REVERSE when finished, ``"sensor_error"`` when the front sensor failed
        and ``"interrupted"`` when a manual command took over.
        """
        rear = self._rear.read_cm()
        steps = 0
        while steps < MAX_REVERSE_STEPS:
            front = self._front.read_cm()
            if front is None:
                self._warn("reverse-front-failed", "Front sensor failed while reversing: stopping.")
                self._stop_if_autonomous()
                return "sensor_error"
            if front > OBSTACLE_THRESHOLD_CM:
                logger.info("Path clear: stopping reverse")
                break
            if rear is None:
                self._warn("rear-unavailable", "Rear sensor gave no reading: not reversing.")
                break
            if rear < MIN_REAR_CLEARANCE_CM:
                logger.info("Obstacle behind at %.1f cm: stopping reverse", rear)
                break

            logger.info("Reverse step %d", steps + 1)
            if not self._run_motion(self._drivetrain.backward, SPEED_REVERSE, REVERSE_STEP_S):
                return "interrupted"
            self._sleep(REVERSE_PAUSE_S)
            steps += 1
            rear = self._rear.read_cm()

        turn = self._drivetrain.turn_left if self._rng.choice((True, False)) else self._drivetrain.turn_right
        if not self._run_motion(turn, SPEED_TURN, AUTONOMOUS_TURN_S):
            return "interrupted"
        return MOVE_REVERSE

    def _run_motion(self, action, speed, duration_s):
        """Run one maneuver, then stop. Returns False (without moving) if a manual command is recent."""
        with self._lock:
            if not self.autonomous_allowed():
                return False
            action(speed)
            try:
                self._sleep(duration_s)
            finally:
                self._drivetrain.stop()
        return True

    def _stop_if_autonomous(self):
        """Stop the motors unless a manual command is in control."""
        with self._lock:
            if self.autonomous_allowed():
                self._drivetrain.stop()

    def _warn(self, key, message):
        """Log a warning at most once every WARNING_INTERVAL_S seconds per key."""
        now = self._clock()
        last = self._last_warning_at.get(key)
        if last is None or now - last >= WARNING_INTERVAL_S:
            self._last_warning_at[key] = now
            logger.warning(message)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    drivetrain = servo = front_sensor = rear_sonar = None
    try:
        init_gpio()
        drivetrain = Drivetrain()
        servo = Servo()
        front_sensor = FrontSensor()
        rear_sonar = RearSonar()

        rover = Rover(drivetrain, servo, front_sensor, rear_sonar)
        threading.Thread(target=serve, args=(rover,), daemon=True).start()
        rover.run_autonomous()
    except KeyboardInterrupt:
        logger.info("Stopped by the user")
    finally:
        logger.info("Stopping motors and releasing GPIO")
        release_gpio(drivetrain, servo, front_sensor, rear_sonar)


if __name__ == "__main__":
    main()
