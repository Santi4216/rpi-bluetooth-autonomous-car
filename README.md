# rpi-bluetooth-autonomous-car

4WD robotic car for Raspberry Pi Zero 2 W with dual control: Bluetooth commands from a serial terminal app and an autonomous obstacle-avoidance mode.

## English

### Overview
This project is a 4WD robotic car controlled by a Raspberry Pi Zero 2 W. It combines manual Bluetooth control through a terminal-style serial app with an autonomous mode that scans the environment and avoids obstacles.

### Hardware
- Raspberry Pi Zero 2 W
- 2x L298N motor drivers, each one controlling 2 DC motors
- 4x DC motors
- HC-SR04 ultrasonic sensor mounted at the rear
- VL53L0X time-of-flight sensor mounted at the front on a micro servo
- 3D-printed chassis
- Separate lithium battery for the motors
- Separate battery for the Raspberry Pi

### How the Autonomous Mode Works
The servo sweeps the VL53L0X at 45°, 90°, and 135°. Based on the measured distances, the rover decides whether to move forward, turn left, turn right, or fall back to reverse-by-steps logic when no path is clear. The rear HC-SR04 is used as a safety check during reverse movement.

### How Bluetooth Control Works
The car uses an SPP Bluetooth profile through PyBluez. It accepts one-character commands from any Bluetooth serial terminal app on a phone, such as Serial Bluetooth Terminal on Android.

Commands:
- `F` forward
- `B` backward
- `L` left
- `R` right
- `S` stop

### How Both Modes Coexist
If no Bluetooth command is received for `TIEMPO_ESPERA` seconds, the autonomous mode starts automatically. Any received Bluetooth command resets the timer.

### Installation and Requirements
1. Install Python 3 and the system Bluetooth tools on Raspberry Pi OS.
2. Clone the repository and install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

This project relies on `adafruit-blinka` for `board` and `busio`, so do not install those modules separately.

3. Pair the phone with the Raspberry Pi using the Bluetooth settings or `bluetoothctl`.
4. Open a serial Bluetooth terminal app on the phone, connect to the Raspberry Pi, and send single-character commands.

Suggested pairing flow with `bluetoothctl`:

```bash
bluetoothctl
power on
agent on
default-agent
scan on
pair <PHONE_MAC>
trust <PHONE_MAC>
connect <PHONE_MAC>
```

### My Individual Contribution
This project was created 100% individually.

### Repository Structure
```text
rover.py
config.py
requirements.txt
README.md
LICENSE
.gitignore
assets/
tests/
```

### Testing
These scripts let you verify each subsystem independently before running the full rover program.

Run them from the project root with:

```bash
python tests/motor_test.py
python tests/servo_test.py
python tests/distance_sensors_test.py
```

Use `motor_test.py` to check the four motors, `servo_test.py` to confirm the servo sweep, and `distance_sensors_test.py` to validate both the rear HC-SR04 and the front VL53L0X.

### Photos
Photos and demo video coming soon.

### License
MIT License.

## Español

### Descripción general
Este proyecto es un carro robótico 4WD controlado por una Raspberry Pi Zero 2 W. Combina control manual por Bluetooth mediante una app tipo terminal serial con un modo autónomo que escanea el entorno y evita obstáculos.

### Hardware
- Raspberry Pi Zero 2 W
- 2x drivers L298N, cada uno controlando 2 motores DC
- 4x motores DC
- Sensor ultrasónico HC-SR04 montado en la parte trasera
- Sensor ToF VL53L0X montado al frente sobre un micro servo
- Chasis impreso en 3D
- Batería de litio separada para los motores
- Batería separada para la Raspberry Pi

### Cómo funciona el modo autónomo
El servo barre el VL53L0X en 45°, 90° y 135°. Según las distancias detectadas, el rover decide avanzar, girar a la izquierda, girar a la derecha o ejecutar una lógica de retroceso por pasos cuando no hay ruta libre. El HC-SR04 trasero se usa como verificación de seguridad durante la reversa.

### Cómo funciona el control Bluetooth
El carro usa un perfil SPP por Bluetooth mediante PyBluez. Acepta comandos de un solo carácter desde cualquier app de terminal Bluetooth serial en el celular, como Serial Bluetooth Terminal en Android.

Comandos:
- `F` avanzar
- `B` retroceder
- `L` izquierda
- `R` derecha
- `S` detener

### Cómo coexisten ambos modos
Si no llega un comando Bluetooth durante `TIEMPO_ESPERA` segundos, el modo autónomo se activa automáticamente. Cualquier comando recibido reinicia el temporizador.

### Instalación y requisitos
1. Instala Python 3 y las herramientas de Bluetooth del sistema en Raspberry Pi OS.
2. Clona el repositorio e instala las dependencias:

```bash
python3 -m pip install -r requirements.txt
```

Este proyecto usa `adafruit-blinka` para `board` y `busio`, así que no instales esos módulos por separado.

3. Empareja el celular con la Raspberry Pi desde la configuración Bluetooth o con `bluetoothctl`.
4. Abre una app de terminal Bluetooth serial en el celular, conéctate a la Raspberry Pi y envía comandos de un solo carácter.

Flujo sugerido con `bluetoothctl`:

```bash
bluetoothctl
power on
agent on
default-agent
scan on
pair <PHONE_MAC>
trust <PHONE_MAC>
connect <PHONE_MAC>
```

### Mi contribución individual
Este proyecto fue realizado 100% de forma individual.

### Estructura del repositorio
```text
rover.py
config.py
requirements.txt
README.md
LICENSE
.gitignore
assets/
tests/
```

### Testing
Estos scripts permiten verificar cada subsistema por separado antes de ejecutar el programa completo del rover.

Ejecuta los diagnósticos desde la raíz del proyecto con:

```bash
python tests/motor_test.py
python tests/servo_test.py
python tests/distance_sensors_test.py
```

Usa `motor_test.py` para comprobar los cuatro motores, `servo_test.py` para confirmar el barrido del servo y `distance_sensors_test.py` para validar tanto el HC-SR04 trasero como el VL53L0X frontal.

### Fotos
Photos and demo video coming soon.

### Licencia
Licencia MIT.