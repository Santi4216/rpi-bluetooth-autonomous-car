"""Shared helpers for the tests: fake hardware, a fake clock and recording stand-ins.

Import this module first in every test file. It puts the project root on ``sys.path`` and
installs the fake Raspberry Pi modules before any rover module is imported.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT, ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import faulthandler   # noqa: E402

import fake_hardware as fake   # noqa: E402,F401  (installs the fake modules)

# The whole suite takes about a second. If something waits forever (for example a sensor loop
# without a timeout), dump the stack and abort instead of hanging a CI run.
faulthandler.dump_traceback_later(60, exit=True)


class FakeClock:
    """A clock that only moves when ``sleep`` is called, so tests run instantly."""

    def __init__(self, now=0.0):
        self.now = now
        self.sleeps = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class StepClock:
    """A clock that advances by a fixed step on every reading (to simulate sensor timing)."""

    def __init__(self, step):
        self.step = step
        self.t = 0.0

    def __call__(self):
        value = self.t
        self.t += self.step
        return value


class RecordingDrivetrain:
    """Records every maneuver as ``(name, speed)``; ``stop`` is recorded as ``("stop", None)``."""

    def __init__(self):
        self.calls = []

    def _record(self, name, speed=None):
        self.calls.append((name, speed))

    def forward(self, speed):
        self._record("forward", speed)

    def backward(self, speed):
        self._record("backward", speed)

    def turn_left(self, speed):
        self._record("turn_left", speed)

    def turn_right(self, speed):
        self._record("turn_right", speed)

    def stop(self):
        self._record("stop")

    def close(self):
        self._record("close")

    @property
    def moves(self):
        """Maneuvers only, without stops."""
        return [call for call in self.calls if call[0] not in ("stop", "close")]


class FakeServo:
    def __init__(self):
        self.angle = None
        self.history = []

    def move_to(self, angle, settle_s=None):
        self.angle = angle
        self.history.append(angle)


class FakeFront:
    """Front sensor whose reading depends on the servo angle.

    ``readings`` maps an angle to a number, ``None`` (read failure) or a list of values returned
    one per call (the last one repeats).
    """

    def __init__(self, servo, readings, available=True):
        self._servo = servo
        self._readings = {angle: (list(value) if isinstance(value, list) else value)
                          for angle, value in readings.items()}
        self.available = available
        self.read_count = 0

    def read_cm(self):
        self.read_count += 1
        value = self._readings.get(self._servo.angle, 0.0)
        if isinstance(value, list):
            return value.pop(0) if len(value) > 1 else value[0]
        return value

    def close(self):
        pass


class FakeRear:
    """Rear sensor returning the given values one per call (the last one repeats)."""

    def __init__(self, values):
        self._values = list(values)
        self.read_count = 0

    def read_cm(self):
        self.read_count += 1
        return self._values.pop(0) if len(self._values) > 1 else self._values[0]

    def close(self):
        pass
