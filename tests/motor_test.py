import time

import RPi.GPIO as GPIO

from config import (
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
    VELOCIDAD_NORMAL,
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


def crear_pwm():
    pwm_motor_1 = GPIO.PWM(ENA, FRECUENCIA_PWM_MOTOR)
    pwm_motor_2 = GPIO.PWM(ENB, FRECUENCIA_PWM_MOTOR)
    pwm_motor_3 = GPIO.PWM(ENA_2, FRECUENCIA_PWM_MOTOR)
    pwm_motor_4 = GPIO.PWM(ENB_2, FRECUENCIA_PWM_MOTOR)

    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4):
        pwm.start(0)

    return pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4


def cambiar_velocidad(pwm_motores, velocidad):
    for pwm in pwm_motores:
        pwm.ChangeDutyCycle(velocidad)


def avanzar():
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.HIGH)
        GPIO.output(in2, GPIO.LOW)


def retroceder():
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.HIGH)


def detener():
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.LOW)


def limpiar_gpio(pwm_motores):
    detener()
    cambiar_velocidad(pwm_motores, 0)
    for pwm in pwm_motores:
        pwm.stop()
    GPIO.cleanup()


def main():
    configurar_gpio()
    pwm_motores = crear_pwm()

    try:
        while True:
            print("Motores avanzando...")
            cambiar_velocidad(pwm_motores, VELOCIDAD_NORMAL)
            avanzar()
            time.sleep(5)

            print("Motores detenidos...")
            detener()
            cambiar_velocidad(pwm_motores, 0)
            time.sleep(1)

            print("Motores retrocediendo...")
            cambiar_velocidad(pwm_motores, VELOCIDAD_NORMAL)
            retroceder()
            time.sleep(5)

            print("Motores detenidos...")
            detener()
            cambiar_velocidad(pwm_motores, 0)
            time.sleep(1)

    except KeyboardInterrupt:
        print("Interrupción detectada. Saliendo del test de motores...")
    finally:
        limpiar_gpio(pwm_motores)


if __name__ == "__main__":
    main()