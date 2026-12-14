# rpi-bluetooth-autonomous-car

4WD robotic car for the Raspberry Pi Zero 2 W with two control modes: manual driving with Bluetooth commands from a phone, and an autonomous obstacle-avoidance mode.

## Overview

A Raspberry Pi Zero 2 W drives four DC motors through two L298N drivers. The car accepts one-character commands from any Bluetooth serial terminal app. When no command arrives for a few seconds it switches to autonomous mode: a servo sweeps a time-of-flight sensor across three angles, and the car drives toward free space, turns, or backs up when it is boxed in. Any new Bluetooth command takes control back.

**Context:** This was the integrated project of the *Microcontrollers and Laboratory* course (embedded systems) at Universidad Militar Nueva Granada, and my first hands-on project with embedded hardware. I designed, built and programmed it on my own.

## Photos and demo

The original v1.0 build on the real car (recorded before the v2.0 revision). The chassis, wiring and electronics were assembled by hand.

<img src="assets/rover-photo.jpg" alt="The car" width="450">

Autonomous obstacle-avoidance mode (click the animation to watch the full video):

[![Autonomous obstacle avoidance](assets/rover-demo.gif)](assets/rover-demo.mp4)

## Hardware

- Raspberry Pi Zero 2 W
- 2x L298N motor drivers, each one controlling 2 DC motors
- 4x DC motors
- HC-SR04 ultrasonic sensor mounted at the rear
- VL53L0X time-of-flight sensor mounted at the front on a micro servo
- 3D-printed chassis
- Separate lithium battery for the motors
- Separate battery for the Raspberry Pi

### Wiring (BCM numbering, as defined in `config.py`)

| Motor | IN1 | IN2 | PWM enable |
|-------|-----|-----|------------|
| 1 | GPIO 17 | GPIO 18 | GPIO 13 (`ENA`) |
| 2 | GPIO 22 | GPIO 23 | GPIO 19 (`ENB`) |
| 3 | GPIO 24 | GPIO 25 | GPIO 12 (`ENA_2`) |
| 4 | GPIO 5 | GPIO 6 | GPIO 16 (`ENB_2`) |

| Device | Connection |
|--------|------------|
| HC-SR04 (rear) | Trigger GPIO 26, Echo GPIO 20 |
| Servo | Signal GPIO 21 |
| VL53L0X (front) | I2C bus (SDA and SCL pins of the Raspberry Pi) |

## How it works

### Autonomous mode

1. The servo points the VL53L0X at 45°, 90° and 135° and reads a distance at each angle, then returns to 90° so the sensor looks ahead.
2. The next maneuver depends on the distance straight ahead (90°):
   - more than 80 cm: drive forward at normal autonomous speed,
   - more than 40 cm: drive forward slowly,
   - otherwise: turn toward the side (45° is left, 135° is right) with the largest distance of at least 60 cm,
   - if no angle reads at least 60 cm: back up in short steps (at most 4) while the way ahead stays blocked and the rear HC-SR04 reads at least 20 cm, then turn in place in a random direction.
3. If a distance sensor fails, the car **stops and logs a warning** instead of guessing: with the front sensor missing it stays still in autonomous mode, and it does not reverse without a rear reading. Bluetooth control keeps working.

All distances, speeds and durations are listed in `config.py`.

### Bluetooth control

The car opens an RFCOMM (serial) server with PyBluez and accepts single-character commands from any Bluetooth serial terminal app, such as Serial Bluetooth Terminal on Android:

| Command | Action |
|---------|--------|
| `F` | forward |
| `B` | backward |
| `L` | turn left |
| `R` | turn right |
| `S` | stop |

Each movement command runs for one second and then stops. Letters are case-insensitive, line endings are ignored, and several letters in one message (for example `FF`) run one after the other.

### How both modes coexist

If no valid Bluetooth command arrives for `IDLE_TIMEOUT_S` seconds (3 by default), autonomous mode starts. A valid command pauses it again. A lock ensures only one mode drives the motors at a time, and the autonomous mode checks before each maneuver that no manual command has arrived in the meantime.

## Installation and usage

1. Install Python 3 and the Bluetooth tools on Raspberry Pi OS.
2. Clone the repository and install the dependencies:

   ```bash
   python3 -m pip install -r requirements.txt
   ```

   The project relies on `adafruit-blinka` for `board` and `busio`, so do not install those modules separately.
3. Pair the phone with the Raspberry Pi from the Bluetooth settings or with `bluetoothctl`:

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
4. Run the rover (start with the wheels off the ground the first time):

   ```bash
   python3 rover.py
   ```
5. Open the serial Bluetooth terminal app on the phone, connect to the Raspberry Pi and send commands. Press `Ctrl+C` on the Pi to stop; the motors are stopped and the GPIO pins released.

## Hardware diagnostics

These scripts check each subsystem on its own before running the full rover. Run them on the Raspberry Pi from any folder:

```bash
python3 diagnostics/motor_check.py             # four motors forward and backward (wheels off the ground)
python3 diagnostics/servo_check.py             # servo sweep from 0° to 180° and back
python3 diagnostics/distance_sensors_check.py  # rear HC-SR04 and front VL53L0X readings
```

## Testing without hardware

The `tests/` folder holds an automated suite that runs on any computer, with no Raspberry Pi, sensors or Bluetooth adapter. It replaces `RPi.GPIO`, the VL53L0X driver and PyBluez with simulated versions, so it is a useful way to test the logic without depending on the physical car.

```bash
python3 -m unittest discover -s tests -v
```

It checks, among other things:

- the motor pin patterns for forward, backward and both turns, against the patterns produced by the original code that ran on the car,
- the navigation decisions for every front distance and for both sides,
- the HC-SR04 timing, including an unplugged sensor, and the VL53L0X conversion,
- that a failed or missing sensor stops the car instead of moving it,
- Bluetooth parsing, including invalid bytes and batched commands,
- that Bluetooth and autonomous commands never drive the motors at the same time,
- a clean shutdown when initialization fails or the user presses `Ctrl+C`.

What it cannot show: real motor behavior, sensor noise, Bluetooth range and pairing, or battery and wiring problems. Those need the physical car.

## Repository structure

```text
.
├── rover.py               # Entry point: Rover class (manual + autonomous modes) and main()
├── bluetooth_control.py   # Bluetooth RFCOMM server and command parsing
├── navigation.py          # Pure decision functions (no hardware access)
├── hardware.py            # Drivetrain, Servo, RearSonar and FrontSensor classes
├── config.py              # Pins, thresholds, speeds and timings
├── diagnostics/           # Hardware check scripts (run on the Raspberry Pi)
├── tests/                 # Simulated-hardware test suite (run anywhere)
├── assets/                # Photo and demo video of the original build
├── requirements.txt
├── CHANGELOG.md           # What changed between v1.0 (original) and v2.0
├── LICENSE
└── README.md
```

## Status and known limitations

- The original version of this car was built and run on the real hardware and is preserved in the `v1.0-original` tag. See [CHANGELOG.md](CHANGELOG.md) for what changed. This revision (English code and documentation, error handling, tests) has been verified **with simulated hardware only**; it has not been run on the car yet.
- Behavior changes in this revision: the car stops when a distance sensor fails (it used to treat a failed front sensor as an obstacle at 0 cm and back up), the servo faces forward after every scan, autonomous driving in open space uses `SPEED_OPEN_SPACE` (40 %) instead of the slow speed (30 %), and one lock coordinates the two modes.
- Between 40 and 60 cm of free space ahead the car still drives forward slowly even when no side is clear, and only turns or reverses below 40 cm.
- The Bluetooth server uses a dynamically assigned RFCOMM channel and does not register a service record. It works with the phone app used during development, but other apps may need the channel to be configured.
- There are no side or front-corner sensors, so obstacles outside the three scanned angles are not seen.

## Author and individual contribution

Built and programmed entirely by David Santiago García Suárez: the construction and wiring of the car and all of the software.

## License

Released under the MIT License (see [LICENSE](LICENSE)).
