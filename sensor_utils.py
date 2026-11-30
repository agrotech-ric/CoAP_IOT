"""Validate incoming readings and tolerate malformed legacy CSV values."""

import math


def finite_number(value, default=None):
    if value is None or value == '' or isinstance(value, bool):
        return default
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError, OverflowError):
        return default


SENSOR_RANGES = {
    **{f'soil{i}': (0, 100) for i in range(1, 6)},
    'ph_level': (0, 14),
    'humidity': (0, 100),
    'temperature': (-100, 150),
    'water_temperature': (-100, 150),
    'ec': (0, 1000000),
    'tds': (0, 1000000),
    'turbidity': (0, 1000000),
    'co2': (0, 1000000),
    'light_level': (0, 1000000),
    'consumption': (0, 1000000000),
}


def validate_readings(data):
    if not isinstance(data, dict):
        raise ValueError('JSON body must be an object')
    if not isinstance(data.get('device_id'), str):
        raise ValueError('device_id must be a string')
    result = dict(data)
    for name, (low, high) in SENSOR_RANGES.items():
        if name not in data or data[name] is None or data[name] == '':
            continue
        value = finite_number(data[name])
        if value is None or not low <= value <= high:
            raise ValueError(f'{name} must be a finite number between {low} and {high}')
        result[name] = value
    return result
