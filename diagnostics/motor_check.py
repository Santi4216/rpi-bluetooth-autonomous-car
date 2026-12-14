"""Hardware diagnostic: drive all four motors forward and backward in a loop.

Run on the Raspberry Pi from any folder:  python3 diagnostics/motor_check.py
Lift the rover so its wheels are off the ground first. Press Ctrl+C to stop.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import SPEED_NORMAL                       # noqa: E402
from hardware import Drivetrain, init_gpio, release_gpio  # noqa: E402


def main():
    drivetrain = None
    try:
        init_gpio()
        drivetrain = Drivetrain()
        while True:
            print("Motors moving forward...")
            drivetrain.forward(SPEED_NORMAL)
            time.sleep(5)

            print("Motors stopped...")
            drivetrain.stop()
            time.sleep(1)

            print("Motors moving backward...")
            drivetrain.backward(SPEED_NORMAL)
            time.sleep(5)

            print("Motors stopped...")
            drivetrain.stop()
            time.sleep(1)
    except KeyboardInterrupt:
        print("Interrupted. Leaving the motor check...")
    finally:
        release_gpio(drivetrain)


if __name__ == "__main__":
    main()
