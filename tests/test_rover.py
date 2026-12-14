import logging
import random
import threading
import unittest
from unittest import mock

import support  # noqa: F401  (must come first)
from support import FakeClock, FakeFront, FakeRear, FakeServo, RecordingDrivetrain, fake

import config
import rover as rover_module
from rover import Rover

OPEN = {45: 10, 90: 100, 135: 10}
MODERATE = {45: 10, 90: 50, 135: 10}
LEFT_CLEAR = {45: 100, 90: 30, 135: 10}
RIGHT_CLEAR = {45: 10, 90: 30, 135: 100}
BOXED_IN = {45: 10, 90: 30, 135: 10}


def build(readings, rear=(100,), front_available=True):
    """Create a Rover on fake hardware, idle long enough for the autonomous mode to run."""
    clock = FakeClock(now=100.0)
    drivetrain = RecordingDrivetrain()
    servo = FakeServo()
    front = FakeFront(servo, readings, available=front_available)
    rear_sonar = FakeRear(rear)
    rover = Rover(drivetrain, servo, front, rear_sonar, clock=clock.time, sleep=clock.sleep,
                  rng=random.Random(1))
    rover._last_command_at = 0.0
    return rover, drivetrain, servo, front, rear_sonar, clock


class ManualModeTests(unittest.TestCase):
    def test_each_command_runs_for_its_duration_and_stops(self):
        cases = {"F": ("forward", config.SPEED_NORMAL, config.BT_MOVE_S),
                 "B": ("backward", config.SPEED_NORMAL, config.BT_MOVE_S),
                 "L": ("turn_left", config.SPEED_TURN, config.BT_TURN_S),
                 "R": ("turn_right", config.SPEED_TURN, config.BT_TURN_S)}
        for command, (name, speed, duration) in cases.items():
            with self.subTest(command=command):
                rover, drivetrain, _, _, _, clock = build(OPEN)
                self.assertTrue(rover.manual_command(command))
                self.assertEqual(drivetrain.calls, [(name, speed), ("stop", None)])
                self.assertEqual(clock.sleeps, [duration])

    def test_stop_command(self):
        rover, drivetrain, _, _, _, clock = build(OPEN)
        self.assertTrue(rover.manual_command("S"))
        self.assertEqual(drivetrain.moves, [])
        self.assertEqual(clock.sleeps, [config.BT_STOP_S])

    def test_lowercase_is_accepted(self):
        rover, drivetrain, *_ = build(OPEN)
        self.assertTrue(rover.manual_command("f"))
        self.assertEqual(drivetrain.moves, [("forward", config.SPEED_NORMAL)])

    def test_unknown_command_is_ignored(self):
        rover, drivetrain, _, _, _, clock = build(OPEN)
        with self.assertLogs("rover", level="WARNING"):
            self.assertFalse(rover.manual_command("X"))
        self.assertEqual(drivetrain.calls, [])
        self.assertTrue(rover.autonomous_allowed())   # an unknown command does not pause the autonomous mode

    def test_motors_are_stopped_even_if_the_command_is_interrupted(self):
        rover, drivetrain, *_ = build(OPEN)
        rover._sleep = mock.Mock(side_effect=RuntimeError("boom"))
        with self.assertRaises(RuntimeError):
            rover.manual_command("F")
        self.assertEqual(drivetrain.calls[-1], ("stop", None))

    def test_a_command_pauses_the_autonomous_mode(self):
        rover, drivetrain, _, _, _, clock = build(OPEN)
        rover.manual_command("S")
        self.assertEqual(rover.autonomous_step(), "waiting")
        self.assertEqual(drivetrain.moves, [])
        clock.now += config.IDLE_TIMEOUT_S + 1
        self.assertEqual(rover.autonomous_step(), "open_space")


class AutonomousMovesTests(unittest.TestCase):
    def test_open_space(self):
        rover, drivetrain, servo, _, _, clock = build(OPEN)
        self.assertEqual(rover.autonomous_step(), "open_space")
        self.assertEqual(drivetrain.moves, [("forward", config.SPEED_OPEN_SPACE)])
        self.assertIn(config.MOVE_OPEN_SPACE_S, clock.sleeps)
        self.assertEqual(drivetrain.calls[-1], ("stop", None))

    def test_moderate_space_is_slower(self):
        rover, drivetrain, _, _, _, clock = build(MODERATE)
        self.assertEqual(rover.autonomous_step(), "moderate")
        self.assertEqual(drivetrain.moves, [("forward", config.SPEED_SLOW)])
        self.assertIn(config.MOVE_MODERATE_S, clock.sleeps)

    def test_turns_toward_the_clear_side(self):
        rover, drivetrain, *_ = build(LEFT_CLEAR)
        self.assertEqual(rover.autonomous_step(), "turn_left")
        self.assertEqual(drivetrain.moves, [("turn_left", config.SPEED_TURN)])

        rover, drivetrain, *_ = build(RIGHT_CLEAR)
        self.assertEqual(rover.autonomous_step(), "turn_right")
        self.assertEqual(drivetrain.moves, [("turn_right", config.SPEED_TURN)])

    def test_servo_scans_every_angle_and_ends_facing_forward(self):
        rover, _, servo, *_ = build(OPEN)
        rover.autonomous_step()
        self.assertEqual(servo.history, [45, 90, 135, 90])


class ReverseTests(unittest.TestCase):
    def test_reverses_in_steps_then_turns(self):
        rover, drivetrain, *_ = build(BOXED_IN)
        self.assertEqual(rover.autonomous_step(), "reverse")
        names = [name for name, _ in drivetrain.moves]
        self.assertEqual(names[:config.MAX_REVERSE_STEPS], ["backward"] * config.MAX_REVERSE_STEPS)
        self.assertIn(names[-1], ("turn_left", "turn_right"))
        self.assertEqual(len(names), config.MAX_REVERSE_STEPS + 1)

    def test_reverse_stops_as_soon_as_the_front_is_clear(self):
        readings = {45: 10, 90: [30, 30, 70], 135: 10}   # scan, first check, second check
        rover, drivetrain, *_ = build(readings)
        rover.autonomous_step()
        self.assertEqual([name for name, _ in drivetrain.moves].count("backward"), 1)

    def test_front_sensor_looks_ahead_while_reversing(self):
        """The original left the servo at 135 degrees, so these readings did not look forward."""
        rover, _, servo, front, *_ = build(BOXED_IN)
        angles = []
        original = front.read_cm
        front.read_cm = lambda: (angles.append(servo.angle), original())[1]
        rover.autonomous_step()
        self.assertEqual(angles[3:], [90] * (len(angles) - 3))

    def test_no_reverse_when_something_is_behind(self):
        rover, drivetrain, *_ = build(BOXED_IN, rear=(config.MIN_REAR_CLEARANCE_CM - 1,))
        rover.autonomous_step()
        self.assertNotIn("backward", [name for name, _ in drivetrain.moves])
        self.assertEqual(len(drivetrain.moves), 1)   # it still turns in place

    def test_no_reverse_when_the_rear_sensor_has_no_reading(self):
        rover, drivetrain, *_ = build(BOXED_IN, rear=(None,))
        with self.assertLogs("rover", level="WARNING"):
            rover.autonomous_step()
        self.assertNotIn("backward", [name for name, _ in drivetrain.moves])

    def test_rear_distance_is_refreshed_after_every_step(self):
        rover, drivetrain, _, _, rear, _ = build(BOXED_IN, rear=(100, 100, 5))
        rover.autonomous_step()
        self.assertEqual([name for name, _ in drivetrain.moves].count("backward"), 2)

    def test_front_sensor_failure_while_reversing_stops_everything(self):
        rover, drivetrain, *_ = build({45: 10, 90: [30, None], 135: 10})
        with self.assertLogs("rover", level="WARNING"):
            self.assertEqual(rover.autonomous_step(), "sensor_error")
        self.assertEqual(drivetrain.moves, [])
        self.assertEqual(drivetrain.calls[-1], ("stop", None))


class SensorFailureTests(unittest.TestCase):
    def test_missing_front_sensor_keeps_the_rover_stopped(self):
        """The original treated a missing sensor as '0 cm' and made the rover reverse and spin."""
        rover, drivetrain, *_ = build(OPEN, front_available=False)
        with self.assertLogs("rover", level="WARNING"):
            self.assertEqual(rover.autonomous_step(), "sensor_unavailable")
        self.assertEqual(drivetrain.moves, [])

    def test_failed_scan_reading_keeps_the_rover_stopped_and_centers_the_servo(self):
        rover, drivetrain, servo, *_ = build({45: 100, 90: 100, 135: None})
        with self.assertLogs("rover", level="WARNING"):
            self.assertEqual(rover.autonomous_step(), "sensor_error")
        self.assertEqual(drivetrain.moves, [])
        self.assertEqual(servo.angle, config.SERVO_CENTER_ANGLE)

    def test_manual_control_still_works_without_the_front_sensor(self):
        rover, drivetrain, *_ = build(OPEN, front_available=False)
        self.assertTrue(rover.manual_command("F"))
        self.assertEqual(drivetrain.moves, [("forward", config.SPEED_NORMAL)])

    def test_repeated_warnings_are_rate_limited(self):
        rover, _, _, _, _, clock = build(OPEN, front_available=False)
        with self.assertLogs("rover", level="WARNING") as captured:
            for _ in range(20):
                rover.autonomous_step()
        self.assertEqual(len(captured.records), 1)
        clock.now += 10
        with self.assertLogs("rover", level="WARNING") as captured:
            rover.autonomous_step()
        self.assertEqual(len(captured.records), 1)


class CoordinationTests(unittest.TestCase):
    def test_autonomous_motion_does_not_interleave_with_a_manual_command(self):
        """While a manual command is moving the motors, an autonomous motion must wait and then yield."""
        clock = FakeClock(now=100.0)
        drivetrain = RecordingDrivetrain()
        servo = FakeServo()
        state = {}

        def sleep(seconds):
            if threading.current_thread() is state.get("manual") and "auto" not in state:
                # The manual command is "moving". Try to start an autonomous motion right now.
                auto = threading.Thread(
                    target=lambda: state.update(result=rover._run_motion(drivetrain.forward, 30, 0.1)))
                state["auto"] = auto
                auto.start()
                auto.join(timeout=0.3)
                state["blocked_while_manual_moves"] = auto.is_alive()
            else:
                clock.sleep(seconds)

        rover = Rover(drivetrain, servo, FakeFront(servo, OPEN), FakeRear([100]),
                      clock=clock.time, sleep=sleep)
        rover._last_command_at = 0.0

        manual = threading.Thread(target=lambda: rover.manual_command("L"))
        state["manual"] = manual
        manual.start()
        manual.join(timeout=3)
        state["auto"].join(timeout=3)

        self.assertTrue(state["blocked_while_manual_moves"])
        self.assertFalse(state["result"])                       # the autonomous motion yielded
        self.assertEqual(drivetrain.moves, [("turn_left", config.SPEED_TURN)])


class MainTests(unittest.TestCase):
    def setUp(self):
        fake.reset_all()

    def test_gpio_init_failure_reports_the_original_error(self):
        """The original raised AttributeError from its cleanup and hid the real problem."""
        fake.GPIO.fail_setup_on = 17
        with mock.patch("hardware.time.sleep"):
            with self.assertRaises(RuntimeError) as caught:
                rover_module.main()
        self.assertIn("pin 17", str(caught.exception))
        self.assertTrue(fake.GPIO.cleaned)

    def test_ctrl_c_stops_the_motors_and_releases_the_gpio(self):
        with mock.patch.object(Rover, "run_autonomous", side_effect=KeyboardInterrupt), \
                mock.patch("rover.serve"), mock.patch("hardware.time.sleep"):
            rover_module.main()
        self.assertTrue(fake.GPIO.cleaned)
        self.assertEqual(tuple(fake.GPIO.levels[pin] for pin in (17, 18, 22, 23, 24, 25, 5, 6)), (0,) * 8)
        self.assertTrue(all(pwm.stopped for pwm in fake.GPIO.pwms.values()))


if __name__ == "__main__":
    unittest.main()
