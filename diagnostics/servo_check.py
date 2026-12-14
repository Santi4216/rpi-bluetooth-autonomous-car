"""Hardware diagnostic: sweep the servo from 0 to 180 degrees and back in a loop.

Run on the Raspberry Pi from any folder:  python3 diagnostics/servo_check.py
Press Ctrl+C to stop.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hardware import Drivetrain, Servo, init_gpio, release_gpio  # noqa: E402

SETTLE_S = 0.3   # Slower than in the rover so the movement is easy to watch
PAUSE_S = 0.15


def main():
    drivetrain = servo = None
    try:
        init_gpio()
        drivetrain = Drivetrain()   # Keeps the motor driver inputs driven low during the check
        servo = Servo()
        while True:
            for angle in range(0, 181, 15):
                print(f"Servo sweeping to {angle} deg")
                servo.move_to(angle, settle_s=SETTLE_S)
                time.sleep(PAUSE_S)

            for angle in range(180, -1, -15):
                print(f"Servo returning to {angle} deg")
                servo.move_to(angle, settle_s=SETTLE_S)
                time.sleep(PAUSE_S)
    except KeyboardInterrupt:
        print("Interrupted. Leaving the servo check...")
    finally:
        release_gpio(drivetrain, servo)


if __name__ == "__main__":
    main()
