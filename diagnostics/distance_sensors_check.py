"""Hardware diagnostic: print the rear HC-SR04 and front VL53L0X readings twice per second.

Run on the Raspberry Pi from any folder:  python3 diagnostics/distance_sensors_check.py
A value of "no reading" means the sensor did not answer. Press Ctrl+C to stop.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hardware import Drivetrain, FrontSensor, RearSonar, init_gpio, release_gpio  # noqa: E402


def format_cm(distance):
    return "no reading" if distance is None else f"{distance} cm"


def main():
    drivetrain = rear = front = None
    try:
        init_gpio()
        drivetrain = Drivetrain()   # Keeps the motor driver inputs driven low during the check
        rear = RearSonar()
        front = FrontSensor()
        while True:
            print(f"Rear HC-SR04: {format_cm(rear.read_cm())} | "
                  f"Front VL53L0X: {format_cm(front.read_cm())}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Interrupted. Leaving the sensor check...")
    finally:
        release_gpio(drivetrain, rear, front)


if __name__ == "__main__":
    main()
