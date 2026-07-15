import time

import RPi.GPIO as GPIO
import adafruit_vl53l0x
import board
import busio

from config import (
    DISTANCIA_MAXIMA_VL53,
    ECHO_PIN,
    ENA,
    ENA_2,
    ENB,
    ENB_2,
    FRECUENCIA_PWM_MOTOR,
    MOTOR_1_IN1,
    MOTOR_1_IN2,
    MOTOR_2_IN1,
    MOTOR_2_IN2,
    MOTOR_3_IN1,
    MOTOR_3_IN2,
    MOTOR_4_IN1,
    MOTOR_4_IN2,
    TRIGGER_PIN,
)


motores = [
    (MOTOR_1_IN1, MOTOR_1_IN2),
    (MOTOR_2_IN1, MOTOR_2_IN2),
    (MOTOR_3_IN1, MOTOR_3_IN2),
    (MOTOR_4_IN1, MOTOR_4_IN2),
]


def configurar_gpio():
    GPIO.setmode(GPIO.BCM)

    for in1, in2 in motores:
        GPIO.setup(in1, GPIO.OUT)
        GPIO.setup(in2, GPIO.OUT)

    for pin in (ENA, ENB, ENA_2, ENB_2):
        GPIO.setup(pin, GPIO.OUT)

    GPIO.setup(TRIGGER_PIN, GPIO.OUT)
    GPIO.setup(ECHO_PIN, GPIO.IN)


def crear_pwm():
    pwm_motor_1 = GPIO.PWM(ENA, FRECUENCIA_PWM_MOTOR)
    pwm_motor_2 = GPIO.PWM(ENB, FRECUENCIA_PWM_MOTOR)
    pwm_motor_3 = GPIO.PWM(ENA_2, FRECUENCIA_PWM_MOTOR)
    pwm_motor_4 = GPIO.PWM(ENB_2, FRECUENCIA_PWM_MOTOR)

    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4):
        pwm.start(0)

    return pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4


def medir_distancia_hcsr04():
    GPIO.output(TRIGGER_PIN, True)
    time.sleep(0.00001)
    GPIO.output(TRIGGER_PIN, False)

    pulse_start = time.time()
    timeout = pulse_start + 0.04
    while GPIO.input(ECHO_PIN) == 0 and time.time() < timeout:
        pulse_start = time.time()

    pulse_end = time.time()
    timeout = pulse_end + 0.04
    while GPIO.input(ECHO_PIN) == 1 and time.time() < timeout:
        pulse_end = time.time()

    duration = pulse_end - pulse_start
    distancia = duration * 17150
    return round(distancia, 2)


def inicializar_vl53():
    try:
        i2c = busio.I2C(board.SCL, board.SDA)
        return adafruit_vl53l0x.VL53L0X(i2c)
    except Exception as error:
        print(f"[VL53L0X] No se pudo inicializar el sensor frontal: {error}")
        return None


def medir_vl53(vl53):
    if vl53 is None:
        return 0.0

    try:
        distancia_mm = vl53.range
        distancia_cm = distancia_mm / 10.0
        return min(distancia_cm, DISTANCIA_MAXIMA_VL53)
    except Exception as error:
        print(f"[VL53L0X] Error leyendo el sensor frontal: {error}")
        return 0.0


def limpiar_gpio(pwm_motores):
    for pwm in pwm_motores:
        pwm.stop()
    GPIO.cleanup()


def main():
    configurar_gpio()
    pwm_motores = crear_pwm()
    vl53 = inicializar_vl53()

    try:
        while True:
            distancia_trasera = medir_distancia_hcsr04()
            distancia_frontal = medir_vl53(vl53)
            print(f"HC-SR04 trasero: {distancia_trasera} cm | VL53L0X frontal: {distancia_frontal} cm")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Interrupción detectada. Saliendo del test de sensores...")
    finally:
        limpiar_gpio(pwm_motores)


if __name__ == "__main__":
    main()