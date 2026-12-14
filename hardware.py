"""Hardware access layer: motors, servo, rear ultrasonic sensor and front time-of-flight sensor.

Every class that can fail at run time reports problems with ``None`` or an exception instead
of returning a made-up distance, so the caller can decide to stop.
"""

import logging
import time
from typing import Optional

import RPi.GPIO as GPIO
import adafruit_vl53l0x
import board
import busio

from config import (
    ECHO_PIN,
    ECHO_TIMEOUT_S,
    ENA,
    ENA_2,
    ENB,
    ENB_2,
    MOTOR_1_IN1,
    MOTOR_1_IN2,
    MOTOR_2_IN1,
    MOTOR_2_IN2,
    MOTOR_3_IN1,
    MOTOR_3_IN2,
    MOTOR_4_IN1,
    MOTOR_4_IN2,
    MOTOR_PWM_FREQUENCY_HZ,
    SERVO_PIN,
    SERVO_PWM_FREQUENCY_HZ,
    SERVO_SETTLE_S,
    TRIGGER_PIN,
    VL53_MAX_RANGE_CM,
)

logger = logging.getLogger(__name__)

SPEED_OF_SOUND_HALF_CM_PER_S = 17150   # 34300 cm/s divided by 2 (the pulse travels there and back)


def init_gpio():
    """Select BCM pin numbering. Call once before creating any other object."""
    GPIO.setmode(GPIO.BCM)


def release_gpio(*components, settle_s=0.5):
    """Stop and close every component that was created, then release the GPIO pins.

    Components that are ``None`` (because their initialization failed) are skipped, so the
    original error is never hidden by a second one raised during cleanup.
    """
    try:
        for component in components:
            if component is not None:
                component.close()
    finally:
        time.sleep(settle_s)
        GPIO.cleanup()


class Drivetrain:
    """Four DC motors behind two L298N drivers.

    Each maneuver is a direction per motor: 1 = forward, -1 = reverse. Turning in place spins
    motors 1 and 3 against motors 2 and 4.
    """

    _FORWARD = (1, 1, 1, 1)
    _BACKWARD = (-1, -1, -1, -1)
    _TURN_RIGHT = (1, -1, 1, -1)
    _TURN_LEFT = (-1, 1, -1, 1)

    def __init__(self):
        self._motors = (
            (MOTOR_1_IN1, MOTOR_1_IN2),
            (MOTOR_2_IN1, MOTOR_2_IN2),
            (MOTOR_3_IN1, MOTOR_3_IN2),
            (MOTOR_4_IN1, MOTOR_4_IN2),
        )
        self._enable_pins = (ENA, ENB, ENA_2, ENB_2)
        self._pwms = []

        # Driver inputs start low so the motors never move while the program starts up.
        for in1, in2 in self._motors:
            GPIO.setup(in1, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(in2, GPIO.OUT, initial=GPIO.LOW)
        for pin in self._enable_pins:
            GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)

        for pin in self._enable_pins:
            pwm = GPIO.PWM(pin, MOTOR_PWM_FREQUENCY_HZ)
            pwm.start(0)
            self._pwms.append(pwm)

    def set_speed(self, speed):
        """Set the duty cycle (0-100 %) of all four motors."""
        if not 0 <= speed <= 100:
            raise ValueError(f"speed must be between 0 and 100, got {speed}")
        for pwm in self._pwms:
            pwm.ChangeDutyCycle(speed)

    def _move(self, directions, speed):
        for (in1, in2), direction in zip(self._motors, directions):
            GPIO.output(in1, GPIO.HIGH if direction > 0 else GPIO.LOW)
            GPIO.output(in2, GPIO.LOW if direction > 0 else GPIO.HIGH)
        self.set_speed(speed)

    def forward(self, speed):
        self._move(self._FORWARD, speed)

    def backward(self, speed):
        self._move(self._BACKWARD, speed)

    def turn_right(self, speed):
        self._move(self._TURN_RIGHT, speed)

    def turn_left(self, speed):
        self._move(self._TURN_LEFT, speed)

    def stop(self):
        """Cut the speed first, then release every direction pin."""
        self.set_speed(0)
        for in1, in2 in self._motors:
            GPIO.output(in1, GPIO.LOW)
            GPIO.output(in2, GPIO.LOW)

    def close(self):
        self.stop()
        for pwm in self._pwms:
            pwm.stop()
        for pin in self._enable_pins:
            GPIO.output(pin, GPIO.LOW)


class Servo:
    """Hobby servo driven with software PWM; it carries the front distance sensor."""

    def __init__(self, pin=SERVO_PIN, frequency_hz=SERVO_PWM_FREQUENCY_HZ, sleep=time.sleep):
        self._sleep = sleep
        GPIO.setup(pin, GPIO.OUT)
        self._pwm = GPIO.PWM(pin, frequency_hz)
        self._pwm.start(0)

    @staticmethod
    def angle_to_duty(angle):
        """Convert 0-180 degrees to a duty cycle (2 % to 12 % at 50 Hz)."""
        if not 0 <= angle <= 180:
            raise ValueError(f"servo angle must be between 0 and 180 degrees, got {angle}")
        return angle / 18 + 2

    def move_to(self, angle, settle_s=SERVO_SETTLE_S):
        """Move to ``angle`` and release the signal afterwards to avoid servo jitter."""
        self._pwm.ChangeDutyCycle(self.angle_to_duty(angle))
        self._sleep(settle_s)
        self._pwm.ChangeDutyCycle(0)

    def close(self):
        self._pwm.stop()


class RearSonar:
    """HC-SR04 ultrasonic sensor used as a safety check when reversing."""

    def __init__(self, trigger_pin=TRIGGER_PIN, echo_pin=ECHO_PIN, timeout_s=ECHO_TIMEOUT_S,
                 clock=time.perf_counter, sleep=time.sleep):
        self._trigger_pin = trigger_pin
        self._echo_pin = echo_pin
        self._timeout_s = timeout_s
        self._clock = clock
        self._sleep = sleep
        GPIO.setup(trigger_pin, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(echo_pin, GPIO.IN)

    def read_cm(self) -> Optional[float]:
        """Return the distance in cm, or ``None`` when no echo arrives (sensor missing or too far)."""
        GPIO.output(self._trigger_pin, True)
        self._sleep(0.00001)
        GPIO.output(self._trigger_pin, False)

        start = self._clock()
        deadline = start + self._timeout_s
        while GPIO.input(self._echo_pin) == 0:       # wait for the echo to rise
            start = self._clock()
            if start > deadline:
                return None

        end = start
        deadline = start + self._timeout_s
        while GPIO.input(self._echo_pin) == 1:       # wait for the echo to fall
            end = self._clock()
            if end > deadline:
                return None

        return round((end - start) * SPEED_OF_SOUND_HALF_CM_PER_S, 2)

    def close(self):
        pass


class FrontSensor:
    """VL53L0X time-of-flight sensor on the I2C bus."""

    def __init__(self):
        self._sensor = None
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            self._sensor = adafruit_vl53l0x.VL53L0X(i2c)
        except Exception as error:   # the driver raises different exception types depending on the failure
            logger.warning("Front VL53L0X sensor could not be initialized: %s", error)

    @property
    def available(self):
        return self._sensor is not None

    def read_cm(self) -> Optional[float]:
        """Return the distance in cm, or ``None`` if the sensor is missing or the read fails."""
        if self._sensor is None:
            return None
        try:
            distance_cm = self._sensor.range / 10.0
        except Exception as error:
            logger.warning("Front VL53L0X read failed: %s", error)
            return None
        return min(distance_cm, VL53_MAX_RANGE_CM)

    def close(self):
        pass
