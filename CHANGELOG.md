# Changelog

## v2.0 - Refactor, error handling and simulated-hardware tests

Status: verified with simulated hardware only. Not yet run on the real car.

### Why
After the original version (v1.0) was built and run on the car, the code was reviewed as part of improving this project as a portfolio piece. The review found error-handling problems that had not shown up during normal use, so the code was reorganized, documented in English and covered with tests.

### Fixed
- The rear sensor read had no timeout: with the sensor unplugged the program hung forever. It now times out and reports no reading.
- A very short echo pulse raised `UnboundLocalError` in the rear sensor read.
- A non-UTF-8 byte on the Bluetooth link raised `UnicodeDecodeError` and silently ended the Bluetooth thread. Invalid bytes are now ignored.
- Commands sent in one packet (for example `FF`) were rejected as unrecognized. Each character is now handled as a command.
- A failure while initializing the GPIO made the cleanup code fail as well and hid the real error.
- A "straight ahead" branch in the navigation logic could never run and was removed.
- The manual (Bluetooth) and autonomous modes could drive the motors at the same time. A lock now coordinates them, and manual commands take priority.
- A missing front sensor returned 0.0 cm, which made the car reverse and spin. The car now stops and logs a warning.
- The servo stayed pointed at 135 degrees after a scan. It now returns to 90 degrees.
- The scripts in `tests/` failed with `ModuleNotFoundError: config`. They are now in `diagnostics/` and add the repository root to the import path.

### Changed
- All code, comments, logs and documentation are in English.
- Code split into `hardware.py`, `navigation.py`, `bluetooth_control.py`, `rover.py` and `config.py`, with duplicated code removed.
- Timers use `time.monotonic()` instead of wall-clock time.
- Autonomous driving in open space (more than 80 cm) uses `SPEED_OPEN_SPACE` (40 %) instead of the slow speed (30 %). The value is in `config.py`.
- The LICENSE now carries the author's full name.

### Added
- 68 unit tests that run without hardware (`python3 -m unittest discover -s tests -v`).
- Tests compare the motor pin patterns against the patterns of the original code.
- Logging and a clean shutdown on Ctrl+C.

### Unchanged on purpose
- All GPIO pins and the Bluetooth setup that worked on the real car.
- The behavior between 40 and 60 cm of free space ahead.

## v1.0 - Original version

Integrated project of the Microcontrollers and Laboratory course (embedded systems) at Universidad Militar Nueva Granada. Built and programmed by the author and run on the real car (Raspberry Pi Zero 2 W, Bluetooth manual control and autonomous obstacle avoidance). Code and comments were in Spanish. It is kept in the `v1.0-original` tag.
