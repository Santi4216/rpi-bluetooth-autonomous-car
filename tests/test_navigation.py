import unittest

import support  # noqa: F401  (must come first)

import config
from navigation import (
    DIRECTION_FORWARD,
    DIRECTION_LEFT,
    DIRECTION_NONE,
    DIRECTION_RIGHT,
    MOVE_MODERATE,
    MOVE_OPEN_SPACE,
    MOVE_REVERSE,
    MOVE_TURN_LEFT,
    MOVE_TURN_RIGHT,
    choose_direction,
    plan_move,
)


class ChooseDirectionTests(unittest.TestCase):
    def test_no_viable_angle(self):
        self.assertEqual(choose_direction({45: 10, 90: 20, 135: 59.9}), (DIRECTION_NONE, None))

    def test_straight_ahead_wins_when_viable(self):
        self.assertEqual(choose_direction({45: 300, 90: 60, 135: 300}), (DIRECTION_FORWARD, 90))

    def test_best_side_is_chosen(self):
        self.assertEqual(choose_direction({45: 100, 90: 10, 135: 70}), (DIRECTION_LEFT, 45))
        self.assertEqual(choose_direction({45: 70, 90: 10, 135: 100}), (DIRECTION_RIGHT, 135))

    def test_tie_goes_to_the_first_scanned_angle(self):
        self.assertEqual(choose_direction({45: 80, 90: 10, 135: 80}), (DIRECTION_LEFT, 45))


class PlanMoveTests(unittest.TestCase):
    def test_open_space(self):
        self.assertEqual(plan_move({45: 10, 90: 90, 135: 10}), (MOVE_OPEN_SPACE, 90))
        self.assertEqual(plan_move({45: 10, 90: 80.1, 135: 10})[0], MOVE_OPEN_SPACE)

    def test_moderate_space(self):
        self.assertEqual(plan_move({45: 10, 90: 80, 135: 10})[0], MOVE_MODERATE)
        self.assertEqual(plan_move({45: 10, 90: 40.1, 135: 10})[0], MOVE_MODERATE)

    def test_blocked_front_turns_toward_the_clear_side(self):
        self.assertEqual(plan_move({45: 100, 90: 30, 135: 10}), (MOVE_TURN_LEFT, 45))
        self.assertEqual(plan_move({45: 10, 90: 30, 135: 100}), (MOVE_TURN_RIGHT, 135))

    def test_boxed_in_reverses(self):
        self.assertEqual(plan_move({45: 10, 90: 30, 135: 10}), (MOVE_REVERSE, None))

    def test_front_exactly_on_the_slow_threshold_is_blocked(self):
        self.assertEqual(plan_move({45: 10, 90: 40, 135: 10})[0], MOVE_REVERSE)

    def test_each_front_distance_leads_to_a_single_branch(self):
        """Regression for the unreachable 'straight ahead' branch of the original code."""
        for front in range(0, 200):
            move, _ = plan_move({45: 10, 90: float(front), 135: 10})
            if front > config.OPEN_SPACE_CM:
                self.assertEqual(move, MOVE_OPEN_SPACE)
            elif front > config.SLOW_THRESHOLD_CM:
                self.assertEqual(move, MOVE_MODERATE)
            else:
                self.assertEqual(move, MOVE_REVERSE)


class ConfigTests(unittest.TestCase):
    def test_default_configuration_is_valid(self):
        config._validate()

    def test_duplicate_pin_is_rejected(self):
        original = config.SERVO_PIN
        config.SERVO_PIN = config.ECHO_PIN
        try:
            with self.assertRaises(ValueError):
                config._validate()
        finally:
            config.SERVO_PIN = original

    def test_inverted_thresholds_are_rejected(self):
        original = config.SLOW_THRESHOLD_CM
        config.SLOW_THRESHOLD_CM = config.OBSTACLE_THRESHOLD_CM + 1
        try:
            with self.assertRaises(ValueError):
                config._validate()
        finally:
            config.SLOW_THRESHOLD_CM = original


if __name__ == "__main__":
    unittest.main()
