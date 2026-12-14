import unittest

import support  # noqa: F401  (must come first)
from support import StepClock, fake

import hardware
from config import ECHO_PIN, ENA, ENA_2, ENB, ENB_2, SERVO_PIN, TRIGGER_PIN

GPIO = fake.GPIO
DIRECTION_PINS = (17, 18, 22, 23, 24, 25, 5, 6)   # motors 1 to 4, IN1 then IN2
ENABLE_PINS = (ENA, ENB, ENA_2, ENB_2)

# Pin levels (in DIRECTION_PINS order) produced by the ORIGINAL rover.py for each maneuver.
# They were captured by running the original functions against the fake GPIO, so these tests
# prove the refactored Drivetrain drives the pins exactly as the code that ran on the rover.
ORIGINAL_PATTERNS = {
    "forward": (1, 0, 1, 0, 1, 0, 1, 0),
    "backward": (0, 1, 0, 1, 0, 1, 0, 1),
    "turn_right": (1, 0, 0, 1, 1, 0, 0, 1),
    "turn_left": (0, 1, 1, 0, 0, 1, 1, 0),
}


def levels():
    return tuple(GPIO.levels[pin] for pin in DIRECTION_PINS)


def duties():
    return tuple(GPIO.pwms[pin].duty for pin in ENABLE_PINS)


class DrivetrainTests(unittest.TestCase):
    def setUp(self):
        fake.reset_all()
        hardware.init_gpio()
        self.drivetrain = hardware.Drivetrain()

    def test_startup_state_is_safe(self):
        self.assertEqual(GPIO.mode, GPIO.BCM)
        self.assertEqual(levels(), (0,) * 8)
        self.assertEqual(duties(), (0, 0, 0, 0))
        self.assertTrue(all(pwm.frequency == 1000 for pwm in GPIO.pwms.values()))

    def test_maneuvers_match_the_original_code(self):
        for name, expected in ORIGINAL_PATTERNS.items():
            with self.subTest(maneuver=name):
                getattr(self.drivetrain, name)(33)
                self.assertEqual(levels(), expected)
                self.assertEqual(duties(), (33, 33, 33, 33))

    def test_stop_cuts_speed_and_releases_all_pins(self):
        self.drivetrain.forward(40)
        self.drivetrain.stop()
        self.assertEqual(levels(), (0,) * 8)
        self.assertEqual(duties(), (0, 0, 0, 0))

    def test_invalid_speed_is_rejected(self):
        for speed in (-1, 101):
            with self.assertRaises(ValueError):
                self.drivetrain.forward(speed)

    def test_close_stops_pwm_and_leaves_enable_pins_low(self):
        self.drivetrain.forward(40)
        self.drivetrain.close()
        self.assertTrue(all(GPIO.pwms[pin].stopped for pin in ENABLE_PINS))
        self.assertEqual(levels(), (0,) * 8)
        self.assertEqual(tuple(GPIO.levels[pin] for pin in ENABLE_PINS), (0, 0, 0, 0))


class ServoTests(unittest.TestCase):
    def setUp(self):
        fake.reset_all()
        self.sleeps = []
        self.servo = hardware.Servo(sleep=self.sleeps.append)

    def test_angle_to_duty_matches_the_original_formula(self):
        self.assertEqual(hardware.Servo.angle_to_duty(0), 2)
        self.assertEqual(hardware.Servo.angle_to_duty(90), 7)
        self.assertEqual(hardware.Servo.angle_to_duty(180), 12)

    def test_out_of_range_angle_is_rejected(self):
        for angle in (-1, 181):
            with self.assertRaises(ValueError):
                self.servo.move_to(angle)

    def test_move_sets_the_duty_then_releases_the_signal(self):
        self.servo.move_to(90)
        self.assertEqual(GPIO.pwms[SERVO_PIN].history, [0, 7.0, 0])
        self.assertEqual(self.sleeps, [0.15])


class RearSonarTests(unittest.TestCase):
    STEP = 0.00005   # 50 microseconds per clock reading

    def make_sonar(self, echo):
        """``echo(t)`` returns the echo pin level at simulated time ``t`` seconds."""
        fake.reset_all()
        step_clock = StepClock(self.STEP)

        def clock():
            if step_clock.t > 1.0:   # a correct read gives up after ~0.08 s; this catches an endless wait
                raise AssertionError("read_cm() did not give up waiting for the echo")
            return step_clock()

        GPIO.input_provider = lambda pin: echo(step_clock.t)
        return hardware.RearSonar(clock=clock, sleep=lambda s: None)

    def test_distance_from_the_echo_pulse(self):
        # A 2 ms pulse corresponds to 2e-3 * 17150 = 34.3 cm.
        sonar = self.make_sonar(lambda t: 1 if 0.001 <= t < 0.003 else 0)
        self.assertAlmostEqual(sonar.read_cm(), 34.3, delta=1.0)

    def test_unplugged_sensor_returns_none_instead_of_hanging(self):
        sonar = self.make_sonar(lambda t: 0)
        self.assertIsNone(sonar.read_cm())

    def test_echo_stuck_high_returns_none(self):
        sonar = self.make_sonar(lambda t: 1)
        self.assertIsNone(sonar.read_cm())

    def test_very_short_pulse_does_not_crash(self):
        """The original code raised UnboundLocalError here."""
        sonar = self.make_sonar(lambda t: 1 if 0.001 <= t < 0.001 + self.STEP else 0)
        reading = sonar.read_cm()
        self.assertTrue(reading is None or reading < 5)

    def test_trigger_pin_is_pulsed(self):
        sonar = self.make_sonar(lambda t: 1 if 0.001 <= t < 0.003 else 0)
        sonar.read_cm()
        self.assertEqual(GPIO.levels[TRIGGER_PIN], 0)
        self.assertEqual(GPIO.directions[ECHO_PIN], GPIO.IN)


class FrontSensorTests(unittest.TestCase):
    def setUp(self):
        fake.reset_all()

    def test_reading_is_converted_to_centimetres(self):
        fake.VL53.range_mm = 500
        sensor = hardware.FrontSensor()
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.read_cm(), 50.0)

    def test_reading_is_capped(self):
        fake.VL53.range_mm = 9000
        self.assertEqual(hardware.FrontSensor().read_cm(), 819.0)

    def test_read_failure_returns_none(self):
        sensor = hardware.FrontSensor()
        fake.VL53.fail_read = True
        self.assertIsNone(sensor.read_cm())

    def test_missing_sensor_is_reported_not_faked(self):
        """The original code returned 0.0 ('safe reading'), which made the rover reverse and spin."""
        fake.VL53.fail_init = True
        sensor = hardware.FrontSensor()
        self.assertFalse(sensor.available)
        self.assertIsNone(sensor.read_cm())


class ReleaseGpioTests(unittest.TestCase):
    class Component:
        def __init__(self, fail=False):
            self.closed = False
            self.fail = fail

        def close(self):
            self.closed = True
            if self.fail:
                raise RuntimeError("close failed")

    def setUp(self):
        fake.reset_all()

    def test_none_components_are_skipped(self):
        component = self.Component()
        hardware.release_gpio(None, component, None, settle_s=0)
        self.assertTrue(component.closed)
        self.assertTrue(GPIO.cleaned)

    def test_gpio_is_released_even_if_a_component_fails_to_close(self):
        with self.assertRaises(RuntimeError):
            hardware.release_gpio(self.Component(fail=True), settle_s=0)
        self.assertTrue(GPIO.cleaned)


if __name__ == "__main__":
    unittest.main()
