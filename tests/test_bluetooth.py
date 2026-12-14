import threading
import unittest

import support  # noqa: F401  (must come first)
from support import FakeClock, FakeFront, FakeRear, FakeServo, RecordingDrivetrain, fake

import bluetooth_control
from rover import Rover


class RecordingRover:
    def __init__(self):
        self.commands = []

    def manual_command(self, command):
        self.commands.append(command)
        return True


class ParseCommandsTests(unittest.TestCase):
    def test_terminal_line_endings_are_ignored(self):
        self.assertEqual(bluetooth_control.parse_commands(b"F\r\n"), ["F"])

    def test_batched_key_presses_become_separate_commands(self):
        self.assertEqual(bluetooth_control.parse_commands(b"ffL"), ["F", "F", "L"])

    def test_invalid_bytes_are_dropped(self):
        self.assertEqual(bluetooth_control.parse_commands(b"\xff"), [])
        self.assertEqual(bluetooth_control.parse_commands(b"\xffF\xfe"), ["F"])

    def test_whitespace_only_gives_nothing(self):
        self.assertEqual(bluetooth_control.parse_commands(b" \r\n\t"), [])


class ServerTests(unittest.TestCase):
    def setUp(self):
        fake.reset_all()
        self.stop = threading.Event()
        fake.BLUETOOTH.on_exhausted = self.stop.set   # end the server when the script runs out

    def serve(self, rover):
        bluetooth_control.serve(rover, stop_event=self.stop, retry_delay_s=0)

    def test_commands_are_forwarded(self):
        fake.BLUETOOTH.connections = [[b"F\r\n", b"S"]]
        rover = RecordingRover()
        self.serve(rover)
        self.assertEqual(rover.commands, ["F", "S"])

    def test_bad_data_does_not_kill_the_server(self):
        """The original raised UnicodeDecodeError in the Bluetooth thread, which ended it silently."""
        fake.BLUETOOTH.connections = [[b"\xff", b"FF\r\n", b"s"]]
        rover = RecordingRover()
        self.serve(rover)
        self.assertEqual(rover.commands, ["F", "F", "S"])

    def test_server_survives_a_lost_link_and_serves_the_next_client(self):
        fake.BLUETOOTH.connections = [[b"F", OSError("link lost")], [b"B"]]
        rover = RecordingRover()
        self.serve(rover)
        self.assertEqual(rover.commands, ["F", "B"])

    def test_failure_to_start_the_server_is_reported_without_crashing(self):
        fake.BLUETOOTH.fail_bind = True
        with self.assertLogs("bluetooth_control", level="ERROR"):
            self.serve(RecordingRover())

    def test_commands_drive_a_real_rover(self):
        fake.BLUETOOTH.connections = [[b"f\r\n"]]
        clock = FakeClock(now=100.0)
        drivetrain = RecordingDrivetrain()
        servo = FakeServo()
        rover = Rover(drivetrain, servo, FakeFront(servo, {}), FakeRear([100]),
                      clock=clock.time, sleep=clock.sleep)
        self.serve(rover)
        self.assertEqual(drivetrain.calls, [("forward", 40), ("stop", None)])


if __name__ == "__main__":
    unittest.main()
