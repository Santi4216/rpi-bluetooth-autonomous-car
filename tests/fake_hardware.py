"""Fake Raspberry Pi hardware so the rover code runs on any computer.

Importing this module installs fake versions of RPi.GPIO, board, busio, adafruit_vl53l0x and
bluetooth in ``sys.modules``. Import it before importing any rover module.
"""

import sys
import types


class FakePWM:
    def __init__(self, pin, frequency):
        self.pin = pin
        self.frequency = frequency
        self.duty = None
        self.stopped = False
        self.history = []

    def start(self, duty):
        self.duty = duty
        self.history.append(duty)

    def ChangeDutyCycle(self, duty):
        if self.stopped:
            raise RuntimeError("ChangeDutyCycle() called after stop()")
        self.duty = duty
        self.history.append(duty)

    def stop(self):
        self.stopped = True


class FakeGPIO(types.ModuleType):
    """Records pin levels and PWM duty cycles. Inputs come from ``input_provider(pin)``."""

    BCM, BOARD = 11, 10
    OUT, IN = 0, 1
    HIGH, LOW = 1, 0

    def __init__(self):
        super().__init__("RPi.GPIO")
        self.reset()

    def reset(self):
        self.mode = None
        self.levels = {}
        self.directions = {}
        self.pwms = {}
        self.cleaned = False
        self.fail_setup_on = None
        self.fail_setmode = False
        self.input_provider = lambda pin: 0

    def setmode(self, mode):
        if self.fail_setmode:
            raise RuntimeError("simulated GPIO failure")
        self.mode = mode

    def setup(self, pin, direction, initial=None):
        if pin == self.fail_setup_on:
            raise RuntimeError(f"simulated failure configuring pin {pin}")
        self.directions[pin] = direction
        if direction == self.OUT:
            self.levels[pin] = initial if initial is not None else self.LOW

    def output(self, pin, value):
        if self.directions.get(pin) != self.OUT:
            raise RuntimeError(f"pin {pin} written before being configured as an output")
        self.levels[pin] = 1 if value else 0

    def input(self, pin):
        return self.input_provider(pin)

    def PWM(self, pin, frequency):
        pwm = FakePWM(pin, frequency)
        self.pwms[pin] = pwm
        return pwm

    def cleanup(self):
        self.cleaned = True


class FakeVL53Settings:
    """Controls the behavior of the fake VL53L0X sensor."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.fail_init = False
        self.range_mm = 1000
        self.fail_read = False


class FakeVL53L0X:
    def __init__(self, i2c):
        if VL53.fail_init:
            raise RuntimeError("Failed to find expected ID register values")

    @property
    def range(self):
        if VL53.fail_read:
            raise OSError("I2C read error")
        return VL53.range_mm


class FakeBluetooth(types.ModuleType):
    """Scripted RFCOMM server. ``connections`` is a list of lists of packets (bytes)."""

    PORT_ANY = 0
    RFCOMM = 1

    def __init__(self):
        super().__init__("bluetooth")
        self.reset()
        outer = self

        class BluetoothSocket:
            def __init__(self, protocol=None):
                self.closed = False

            def bind(self, address):
                if outer.fail_bind:
                    raise OSError("simulated Bluetooth failure")

            def listen(self, backlog):
                pass

            def getsockname(self):
                return ("00:00:00:00:00:00", 1)

            def accept(self):
                if not outer.connections:
                    outer.on_exhausted()
                    raise OSError("no more scripted connections")
                return _Client(outer.connections.pop(0)), ("AA:BB:CC:DD:EE:FF", 1)

            def close(self):
                self.closed = True

        class _Client:
            def __init__(self, packets):
                self.packets = list(packets)
                self.closed = False

            def recv(self, size):
                if not self.packets:
                    return b""
                packet = self.packets.pop(0)
                if isinstance(packet, Exception):
                    raise packet
                return packet

            def close(self):
                self.closed = True

        self.BluetoothSocket = BluetoothSocket

    def reset(self):
        self.connections = []
        self.fail_bind = False
        self.on_exhausted = lambda: None


GPIO = FakeGPIO()
VL53 = FakeVL53Settings()
BLUETOOTH = FakeBluetooth()


def reset_all():
    GPIO.reset()
    VL53.reset()
    BLUETOOTH.reset()


def _install():
    rpi = types.ModuleType("RPi")
    rpi.GPIO = GPIO
    sys.modules["RPi"] = rpi
    sys.modules["RPi.GPIO"] = GPIO

    board = types.ModuleType("board")
    board.SCL, board.SDA = "SCL", "SDA"
    sys.modules["board"] = board

    busio = types.ModuleType("busio")
    busio.I2C = lambda scl, sda: object()
    sys.modules["busio"] = busio

    vl53_module = types.ModuleType("adafruit_vl53l0x")
    vl53_module.VL53L0X = FakeVL53L0X
    sys.modules["adafruit_vl53l0x"] = vl53_module

    sys.modules["bluetooth"] = BLUETOOTH


_install()
