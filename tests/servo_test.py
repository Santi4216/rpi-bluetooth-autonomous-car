import time

import RPi.GPIO as GPIO

from config import (
    ECHO_PIN,
    ENA,
    ENA_2,
    ENB,
    ENB_2,
    FRECUENCIA_PWM_MOTOR,
    FRECUENCIA_PWM_SERVO,
    MOTOR_1_IN1,
    MOTOR_1_IN2,
    MOTOR_2_IN1,
    MOTOR_2_IN2,
    MOTOR_3_IN1,
    MOTOR_3_IN2,
    MOTOR_4_IN1,
    MOTOR_4_IN2,
    SERVO_PIN,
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
    GPIO.setup(SERVO_PIN, GPIO.OUT)


def crear_pwm():
    pwm_motor_1 = GPIO.PWM(ENA, FRECUENCIA_PWM_MOTOR)
    pwm_motor_2 = GPIO.PWM(ENB, FRECUENCIA_PWM_MOTOR)
    pwm_motor_3 = GPIO.PWM(ENA_2, FRECUENCIA_PWM_MOTOR)
    pwm_motor_4 = GPIO.PWM(ENB_2, FRECUENCIA_PWM_MOTOR)
    pwm_servo = GPIO.PWM(SERVO_PIN, FRECUENCIA_PWM_SERVO)

    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4):
        pwm.start(0)
    pwm_servo.start(0)

    return pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4, pwm_servo


def mover_servo(pwm_servo, angulo):
    duty = angulo / 18 + 2
    pwm_servo.ChangeDutyCycle(duty)
    time.sleep(0.3)
    pwm_servo.ChangeDutyCycle(0)


def detener_todos_los_motores(pwm_motores):
    for pwm in pwm_motores:
        pwm.ChangeDutyCycle(0)

    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.LOW)


def limpiar_gpio(pwm_motores, pwm_servo):
    detener_todos_los_motores(pwm_motores)
    for pwm in pwm_motores:
        pwm.stop()
    pwm_servo.stop()
    GPIO.cleanup()


def main():
    configurar_gpio()
    pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4, pwm_servo = crear_pwm()
    pwm_motores = (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4)

    try:
        while True:
            for angulo in range(0, 181, 15):
                print(f"Servo barrido hacia {angulo}°")
                mover_servo(pwm_servo, angulo)
                time.sleep(0.15)

            for angulo in range(180, -1, -15):
                print(f"Servo regreso hacia {angulo}°")
                mover_servo(pwm_servo, angulo)
                time.sleep(0.15)

    except KeyboardInterrupt:
        print("Interrupción detectada. Saliendo del test de servo...")
    finally:
        limpiar_gpio(pwm_motores, pwm_servo)


if __name__ == "__main__":
    main()