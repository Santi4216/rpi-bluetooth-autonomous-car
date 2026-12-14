"""Configuration for the Bluetooth and autonomous 4WD rover.

Conventions
-----------
* GPIO numbers use BCM numbering.
* Distances are in centimetres, times in seconds.
* Speeds are PWM duty cycles in percent (0-100).
"""

# --- L298N motor drivers ------------------------------------------------------
# Direction pins of each motor.
MOTOR_1_IN1, MOTOR_1_IN2 = 17, 18
MOTOR_2_IN1, MOTOR_2_IN2 = 22, 23
MOTOR_3_IN1, MOTOR_3_IN2 = 24, 25
MOTOR_4_IN1, MOTOR_4_IN2 = 5, 6

# Enable pins driven with PWM (speed control). The order matches motors 1 to 4.
ENA, ENB, ENA_2, ENB_2 = 13, 19, 12, 16

# --- Sensors and servo --------------------------------------------------------
TRIGGER_PIN, ECHO_PIN = 26, 20   # Rear HC-SR04 ultrasonic sensor
SERVO_PIN = 21                   # Micro servo that carries the front VL53L0X

# --- Distance thresholds (cm) -------------------------------------------------
OBSTACLE_THRESHOLD_CM = 60       # An angle is a viable path when it reads at least this much
SLOW_THRESHOLD_CM = 40           # Below this the front is considered blocked
OPEN_SPACE_CM = 80               # Above this the front is considered wide open
MIN_REAR_CLEARANCE_CM = 20       # Do not reverse when the rear sensor reads less than this

# --- Speeds (PWM duty cycle, %) -----------------------------------------------
SPEED_NORMAL = 40                # Manual forward and backward
SPEED_SLOW = 30                  # Autonomous driving in moderate space
SPEED_TURN = 30                  # Turning in place
SPEED_REVERSE = 30               # Autonomous reverse steps
SPEED_OPEN_SPACE = 40            # Autonomous driving when more than OPEN_SPACE_CM is free

# --- Timings (s) --------------------------------------------------------------
IDLE_TIMEOUT_S = 3               # Autonomous mode starts after this long without a Bluetooth command
AUTONOMOUS_POLL_S = 0.1          # Polling period while waiting, and pause between scan readings
AUTONOMOUS_CYCLE_PAUSE_S = 0.1   # Pause after each autonomous maneuver

BT_MOVE_S = 1.0                  # Duration of a manual forward or backward command
BT_TURN_S = 1.0                  # Duration of a manual turn command
BT_STOP_S = 1.0                  # Pause after a manual stop command

SERVO_SETTLE_S = 0.15            # Time given to the servo to reach an angle
MOVE_OPEN_SPACE_S = 0.6          # Autonomous drive time in open space
MOVE_MODERATE_S = 0.5            # Autonomous drive time in moderate space
AUTONOMOUS_TURN_S = 0.4          # Autonomous turn time
REVERSE_STEP_S = 0.3             # Duration of one reverse step
REVERSE_PAUSE_S = 0.1            # Pause between reverse steps

# --- Scanning and reversing ---------------------------------------------------
SCAN_ANGLES = (45, 90, 135)      # Servo angles scanned by the front sensor (degrees)
SERVO_CENTER_ANGLE = 90          # Straight ahead; the servo returns here after every scan
MAX_REVERSE_STEPS = 4

# --- Low-level parameters -----------------------------------------------------
MOTOR_PWM_FREQUENCY_HZ = 1000
SERVO_PWM_FREQUENCY_HZ = 50
VL53_MAX_RANGE_CM = 819.0        # Upper limit applied to VL53L0X readings
ECHO_TIMEOUT_S = 0.04            # Maximum wait for each edge of the HC-SR04 echo pulse


def _validate():
    """Fail early, with a clear message, on a configuration that cannot work."""
    pins = [
        MOTOR_1_IN1, MOTOR_1_IN2, MOTOR_2_IN1, MOTOR_2_IN2,
        MOTOR_3_IN1, MOTOR_3_IN2, MOTOR_4_IN1, MOTOR_4_IN2,
        ENA, ENB, ENA_2, ENB_2, TRIGGER_PIN, ECHO_PIN, SERVO_PIN,
    ]
    if len(set(pins)) != len(pins):
        raise ValueError("config.py: a GPIO pin is assigned more than once")
    if not SLOW_THRESHOLD_CM <= OBSTACLE_THRESHOLD_CM < OPEN_SPACE_CM:
        raise ValueError("config.py: expected SLOW_THRESHOLD_CM <= OBSTACLE_THRESHOLD_CM < OPEN_SPACE_CM")
    if SERVO_CENTER_ANGLE not in SCAN_ANGLES:
        raise ValueError("config.py: SERVO_CENTER_ANGLE must be one of SCAN_ANGLES")
    if any(not 0 <= angle <= 180 for angle in SCAN_ANGLES):
        raise ValueError("config.py: SCAN_ANGLES must be between 0 and 180 degrees")
    speeds = (SPEED_NORMAL, SPEED_SLOW, SPEED_TURN, SPEED_REVERSE, SPEED_OPEN_SPACE)
    if any(not 0 <= speed <= 100 for speed in speeds):
        raise ValueError("config.py: speeds must be between 0 and 100")


_validate()
