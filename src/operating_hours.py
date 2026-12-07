from errors import InvalidOperationError

NIGHT_END_HOUR = 5


def is_night(timestamp):
    return timestamp.hour < NIGHT_END_HOUR


def check_operating_hours(timestamp):
    if is_night(timestamp):
        raise InvalidOperationError("operations are unavailable from 00:00 to 05:00")
