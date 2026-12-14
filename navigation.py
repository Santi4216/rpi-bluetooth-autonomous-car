"""Navigation decisions. Pure functions: no hardware access, so they can be tested anywhere."""

from config import (
    OBSTACLE_THRESHOLD_CM,
    OPEN_SPACE_CM,
    SERVO_CENTER_ANGLE,
    SLOW_THRESHOLD_CM,
)

# Result of choose_direction()
DIRECTION_NONE = "none"
DIRECTION_FORWARD = "forward"
DIRECTION_LEFT = "left"
DIRECTION_RIGHT = "right"

# Result of plan_move()
MOVE_OPEN_SPACE = "open_space"
MOVE_MODERATE = "moderate"
MOVE_TURN_LEFT = "turn_left"
MOVE_TURN_RIGHT = "turn_right"
MOVE_REVERSE = "reverse"


def choose_direction(distances, threshold=OBSTACLE_THRESHOLD_CM, center_angle=SERVO_CENTER_ANGLE):
    """Pick the best viable scan angle.

    ``distances`` maps a servo angle to a distance in cm. Angles below the center are on the left
    and angles above it on the right. Straight ahead wins whenever it is viable; otherwise the
    angle with the largest distance wins (the first one scanned on a tie).

    Returns ``(direction, angle)``; ``(DIRECTION_NONE, None)`` when no angle is viable.
    """
    viable = {angle: distance for angle, distance in distances.items() if distance >= threshold}
    if not viable:
        return DIRECTION_NONE, None
    if center_angle in viable:
        return DIRECTION_FORWARD, center_angle
    best = max(viable, key=viable.get)
    return (DIRECTION_LEFT if best < center_angle else DIRECTION_RIGHT), best


def plan_move(distances):
    """Decide the next autonomous maneuver from a scan. Returns ``(move, angle)``.

    1. More than OPEN_SPACE_CM free ahead: drive forward.
    2. More than SLOW_THRESHOLD_CM free ahead: drive forward, more slowly.
    3. Otherwise turn toward the best viable side.
    4. If there is no viable side, reverse.
    """
    front = distances.get(SERVO_CENTER_ANGLE, 0.0)
    if front > OPEN_SPACE_CM:
        return MOVE_OPEN_SPACE, SERVO_CENTER_ANGLE
    if front > SLOW_THRESHOLD_CM:
        return MOVE_MODERATE, SERVO_CENTER_ANGLE

    direction, angle = choose_direction(distances)
    if direction == DIRECTION_FORWARD:   # only when the two thresholds are equal and the front sits exactly on them
        return MOVE_MODERATE, angle
    if direction == DIRECTION_LEFT:
        return MOVE_TURN_LEFT, angle
    if direction == DIRECTION_RIGHT:
        return MOVE_TURN_RIGHT, angle
    return MOVE_REVERSE, None
