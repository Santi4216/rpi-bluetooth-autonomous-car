import random
import threading
import time

import RPi.GPIO as GPIO
import adafruit_vl53l0x
import board
import busio
from bluetooth import BluetoothSocket, PORT_ANY, RFCOMM

from config import (
    ANGULOS_ESCANEO,
    DISTANCIA_MAXIMA_VL53,
    ENA,
    ENA_2,
    ENB,
    ENB_2,
    ECHO_PIN,
    FRECUENCIA_PWM_MOTOR,
    FRECUENCIA_PWM_SERVO,
    MAX_PASOS_RETROCESO,
    MOTOR_1_IN1,
    MOTOR_1_IN2,
    MOTOR_2_IN1,
    MOTOR_2_IN2,
    MOTOR_3_IN1,
    MOTOR_3_IN2,
    MOTOR_4_IN1,
    MOTOR_4_IN2,
    SERVO_PIN,
    TIEMPO_ESPERA,
    TIEMPO_GIRO_BT,
    TIEMPO_MOVIMIENTO_BT,
    TIEMPO_PAUSA_RETROCESO,
    TIEMPO_PASO_RETROCESO,
    TIEMPO_POLLING_AUTONOMO,
    TIEMPO_SERVO_ASENTAMIENTO,
    TIEMPO_STOP_BT,
    TRIGGER_PIN,
    UMBRAL,
    UMBRAL_LENTO,
    UMBRAL_RETROCESO,
    VELOCIDAD_GIRO,
    VELOCIDAD_LENTA,
    VELOCIDAD_NORMAL,
    VELOCIDAD_RETROCESO,
)


motores = [
    (MOTOR_1_IN1, MOTOR_1_IN2),
    (MOTOR_2_IN1, MOTOR_2_IN2),
    (MOTOR_3_IN1, MOTOR_3_IN2),
    (MOTOR_4_IN1, MOTOR_4_IN2),
]

pwm_motor_1 = None
pwm_motor_2 = None
pwm_motor_3 = None
pwm_motor_4 = None
pwm_servo = None
vl53 = None

ultimo_comando = None
tiempo_ultimo_comando = time.time()


def inicializar_gpio():
    global pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4, pwm_servo

    GPIO.setmode(GPIO.BCM)

    for in1, in2 in motores:
        GPIO.setup(in1, GPIO.OUT)
        GPIO.setup(in2, GPIO.OUT)

    for pin in (ENA, ENB, ENA_2, ENB_2):
        GPIO.setup(pin, GPIO.OUT)

    pwm_motor_1 = GPIO.PWM(ENA, FRECUENCIA_PWM_MOTOR)
    pwm_motor_2 = GPIO.PWM(ENB, FRECUENCIA_PWM_MOTOR)
    pwm_motor_3 = GPIO.PWM(ENA_2, FRECUENCIA_PWM_MOTOR)
    pwm_motor_4 = GPIO.PWM(ENB_2, FRECUENCIA_PWM_MOTOR)

    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4):
        pwm.start(0)

    GPIO.setup(TRIGGER_PIN, GPIO.OUT)
    GPIO.setup(ECHO_PIN, GPIO.IN)
    GPIO.setup(SERVO_PIN, GPIO.OUT)

    pwm_servo = GPIO.PWM(SERVO_PIN, FRECUENCIA_PWM_SERVO)
    pwm_servo.start(0)


def inicializar_vl53():
    global vl53

    try:
        i2c = busio.I2C(board.SCL, board.SDA)
        vl53 = adafruit_vl53l0x.VL53L0X(i2c)
    except Exception as error:
        vl53 = None
        print(f"[VL53L0X] No se pudo inicializar el sensor frontal: {error}")


def cambiar_velocidad(velocidad):
    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4):
        pwm.ChangeDutyCycle(velocidad)


def avanzar():
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.HIGH)
        GPIO.output(in2, GPIO.LOW)


def retroceder():
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.HIGH)


def girar_derecha():
    GPIO.output(MOTOR_1_IN1, GPIO.HIGH)
    GPIO.output(MOTOR_1_IN2, GPIO.LOW)
    GPIO.output(MOTOR_2_IN1, GPIO.LOW)
    GPIO.output(MOTOR_2_IN2, GPIO.HIGH)
    GPIO.output(MOTOR_3_IN1, GPIO.HIGH)
    GPIO.output(MOTOR_3_IN2, GPIO.LOW)
    GPIO.output(MOTOR_4_IN1, GPIO.LOW)
    GPIO.output(MOTOR_4_IN2, GPIO.HIGH)


def girar_izquierda():
    GPIO.output(MOTOR_1_IN1, GPIO.LOW)
    GPIO.output(MOTOR_1_IN2, GPIO.HIGH)
    GPIO.output(MOTOR_2_IN1, GPIO.HIGH)
    GPIO.output(MOTOR_2_IN2, GPIO.LOW)
    GPIO.output(MOTOR_3_IN1, GPIO.LOW)
    GPIO.output(MOTOR_3_IN2, GPIO.HIGH)
    GPIO.output(MOTOR_4_IN1, GPIO.HIGH)
    GPIO.output(MOTOR_4_IN2, GPIO.LOW)


def detener():
    cambiar_velocidad(0)
    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.LOW)


def mover_servo(angulo):
    duty = angulo / 18 + 2
    pwm_servo.ChangeDutyCycle(duty)
    time.sleep(TIEMPO_SERVO_ASENTAMIENTO)
    pwm_servo.ChangeDutyCycle(0)


def medir_distancia_trasera():
    GPIO.output(TRIGGER_PIN, True)
    time.sleep(0.00001)
    GPIO.output(TRIGGER_PIN, False)

    start = time.time()
    while GPIO.input(ECHO_PIN) == 0:
        start = time.time()

    while GPIO.input(ECHO_PIN) == 1:
        end = time.time()

    duracion = end - start
    distancia = duracion * 17150
    return round(distancia, 2)


def medir_con_vl53():
    if vl53 is None:
        print("[VL53L0X] Sensor frontal no disponible; usando lectura segura.")
        return 0.0

    try:
        distancia_mm = vl53.range
        distancia_cm = distancia_mm / 10.0
        return min(distancia_cm, DISTANCIA_MAXIMA_VL53)
    except Exception as error:
        print(f"[VL53L0X] Error leyendo distancia en tiempo de ejecución: {error}")
        return 0.0


def escanear_entorno():
    resultados = {}
    for angulo in ANGULOS_ESCANEO:
        mover_servo(angulo)
        distancia = medir_con_vl53()
        resultados[angulo] = distancia
        print(f"  Ángulo {angulo}° -> {distancia} cm")
        time.sleep(TIEMPO_POLLING_AUTONOMO)
    return resultados


def decidir_movimiento(distancias):
    viables = {angulo: distancia for angulo, distancia in distancias.items() if distancia >= UMBRAL}
    if not viables:
        return "fallback", None
    if 90 in viables:
        return "frente", 90
    mejor = max(viables, key=viables.get)
    if mejor < 90:
        return "izquierda", mejor
    return "derecha", mejor


def modo_automatico():
    global tiempo_ultimo_comando

    while True:
        if time.time() - tiempo_ultimo_comando > TIEMPO_ESPERA:
            print("\n[Modo automático activado]")
            distancias = escanear_entorno()
            accion, angulo = decidir_movimiento(distancias)
            distancia_trasera = medir_distancia_trasera()
            distancia_frontal = distancias.get(90, 0)

            if distancia_frontal > 80:
                print("Avanzar: espacio amplio")
                avanzar()
                cambiar_velocidad(VELOCIDAD_LENTA)
                time.sleep(0.6)
            elif distancia_frontal > UMBRAL_LENTO:
                print("Avanzar despacio: espacio moderado")
                avanzar()
                cambiar_velocidad(VELOCIDAD_LENTA)
                time.sleep(0.5)
            elif accion in ["izquierda", "derecha"]:
                print(f"Girar {accion} (ángulo {angulo})")
                if accion == "izquierda":
                    girar_izquierda()
                else:
                    girar_derecha()
                cambiar_velocidad(VELOCIDAD_GIRO)
                time.sleep(0.4)
            elif accion == "frente":
                print("Avance controlado al frente")
                avanzar()
                cambiar_velocidad(VELOCIDAD_LENTA)
                time.sleep(0.2)
            else:
                print("No hay ruta libre, retroceso seguro")
                pasos = 0
                while pasos < MAX_PASOS_RETROCESO:
                    distancia_frontal_actual = medir_con_vl53()
                    if distancia_frontal_actual > UMBRAL:
                        print("Ruta despejada. Deteniendo reversa.")
                        break

                    if distancia_trasera < UMBRAL_RETROCESO:
                        print(f"Obstáculo trasero a {distancia_trasera} cm, deteniendo.")
                        break

                    print(f"Retrocediendo paso {pasos + 1}")
                    retroceder()
                    cambiar_velocidad(VELOCIDAD_RETROCESO)
                    time.sleep(TIEMPO_PASO_RETROCESO)
                    detener()
                    time.sleep(TIEMPO_PAUSA_RETROCESO)
                    pasos += 1
                    distancia_trasera = medir_distancia_trasera()

                if random.choice([True, False]):
                    girar_izquierda()
                else:
                    girar_derecha()
                cambiar_velocidad(VELOCIDAD_GIRO)
                time.sleep(0.4)

            detener()
            time.sleep(0.1)
        else:
            time.sleep(TIEMPO_POLLING_AUTONOMO)


def bluetooth_escuchar():
    global ultimo_comando, tiempo_ultimo_comando

    try:
        server_sock = BluetoothSocket(RFCOMM)
        server_sock.bind(("", PORT_ANY))
        server_sock.listen(1)
    except Exception as error:
        print(f"[Bluetooth] No se pudo iniciar el servidor RFCOMM: {error}")
        return

    port = server_sock.getsockname()[1]
    print(f"Esperando conexión Bluetooth en puerto {port}")

    try:
        while True:
            try:
                client_sock, client_info = server_sock.accept()
            except Exception as error:
                print(f"[Bluetooth] Error aceptando conexión: {error}")
                time.sleep(1)
                continue

            print("Conectado a", client_info)
            try:
                while True:
                    try:
                        data = client_sock.recv(1024)
                    except Exception as error:
                        print(f"[Bluetooth] Error recibiendo datos: {error}")
                        break

                    if not data:
                        break

                    comando = data.decode("utf-8").strip().upper()
                    print(f"Comando recibido: {comando}")

                    ultimo_comando = comando
                    tiempo_ultimo_comando = time.time()

                    if comando == "F":
                        avanzar()
                        cambiar_velocidad(VELOCIDAD_NORMAL)
                        time.sleep(TIEMPO_MOVIMIENTO_BT)
                    elif comando == "B":
                        retroceder()
                        cambiar_velocidad(VELOCIDAD_NORMAL)
                        time.sleep(TIEMPO_MOVIMIENTO_BT)
                    elif comando == "L":
                        girar_izquierda()
                        cambiar_velocidad(VELOCIDAD_GIRO)
                        time.sleep(TIEMPO_GIRO_BT)
                    elif comando == "R":
                        girar_derecha()
                        cambiar_velocidad(VELOCIDAD_GIRO)
                        time.sleep(TIEMPO_GIRO_BT)
                    elif comando == "S":
                        detener()
                        time.sleep(TIEMPO_STOP_BT)
                    else:
                        print("Comando no reconocido")
                        continue

                    detener()
            finally:
                client_sock.close()
                print("[Bluetooth] Conexión cerrada")
    finally:
        server_sock.close()


def limpiar_gpio():
    detener()
    for pwm in (pwm_motor_1, pwm_motor_2, pwm_motor_3, pwm_motor_4, pwm_servo):
        if pwm is not None:
            pwm.ChangeDutyCycle(0)
            pwm.stop()

    for in1, in2 in motores:
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.LOW)

    for pin in (ENA, ENB, ENA_2, ENB_2):
        GPIO.output(pin, GPIO.LOW)

    if pwm_servo is not None:
        pwm_servo.ChangeDutyCycle(0)

    time.sleep(0.5)
    GPIO.cleanup()


def main():
    try:
        inicializar_gpio()
        inicializar_vl53()

        hilo_bt = threading.Thread(target=bluetooth_escuchar, daemon=True)
        hilo_bt.start()
        modo_automatico()
    except KeyboardInterrupt:
        print("Programa detenido por usuario")
    finally:
        print("Limpiando GPIO y deteniendo motores")
        limpiar_gpio()


if __name__ == "__main__":
    main()