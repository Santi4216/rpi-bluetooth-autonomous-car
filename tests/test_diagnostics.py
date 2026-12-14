import importlib.util
import unittest
from unittest import mock

import support  # noqa: F401  (must come first)
from support import ROOT, fake


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "diagnostics" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DiagnosticsTests(unittest.TestCase):
    """Each diagnostic script must start, run and exit cleanly on Ctrl+C, leaving the pins released."""

    def run_diagnostic(self, name):
        fake.reset_all()
        fake.VL53.range_mm = 400
        module = load(name)
        calls = []

        def fake_sleep(seconds):
            calls.append(seconds)
            if len(calls) == 2:      # let the loop run once, then simulate Ctrl+C
                raise KeyboardInterrupt

        with mock.patch("time.sleep", fake_sleep):
            module.main()
        self.assertTrue(fake.GPIO.cleaned)
        self.assertEqual(tuple(fake.GPIO.levels[pin] for pin in (17, 18, 22, 23, 24, 25, 5, 6)), (0,) * 8)

    def test_motor_check(self):
        self.run_diagnostic("motor_check")

    def test_servo_check(self):
        self.run_diagnostic("servo_check")

    def test_distance_sensors_check(self):
        self.run_diagnostic("distance_sensors_check")


if __name__ == "__main__":
    unittest.main()
