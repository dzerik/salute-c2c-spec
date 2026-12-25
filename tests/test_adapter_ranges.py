"""Public range rules for device adapters, independent of the optional models."""

import math

import pytest

from salute_c2c_spec import FEATURES
from salute_c2c_spec.ranges import clamp_to_bounds, documented_bounds, documented_integer_bounds, narrowed_bounds


def test_usage_separates_writable_commands_from_sensor_reports():
    assert FEATURES["volume"].writable
    assert FEATURES["on_off"].writable
    assert not FEATURES["online"].writable


def test_boiler_override_applies_only_to_its_temperature_setpoint():
    assert documented_bounds("hvac_boiler", "hvac_temp_set") == (5, 80)
    assert documented_bounds(None, "hvac_temp_set") == (5, 50)
    assert documented_bounds("hvac_boiler", "temperature") == (-400, 2000)
    assert documented_bounds("hvac_boiler", "vendor_mode") is None


@pytest.mark.parametrize(("value", "expected"), [(2, 5), (5, 5), (25.5, 25.5), (80, 80), (90, 80)])
def test_clamping_is_inclusive(value, expected):
    assert clamp_to_bounds(value, (5, 80)) == expected


def test_missing_range_and_nonfinite_readings_are_not_replaced_by_limits():
    assert clamp_to_bounds(-7.5, None) == -7.5
    assert math.isnan(clamp_to_bounds(math.nan, (0, 1)))
    assert clamp_to_bounds(math.inf, (0, 1)) == math.inf


@pytest.mark.parametrize(
    ("low", "high", "expected"), [(0, 25, (5, 25)), (18, 90, (18, 80)), (10, 10, (10, 10)), (90, 100, (5, 80))]
)
def test_user_range_intersects_the_boiler_profile_or_falls_back_to_it(low, high, expected):
    assert narrowed_bounds("hvac_boiler", "hvac_temp_set", low, high) == expected


def test_integer_ranges_round_inward_until_no_integer_would_be_left():
    assert documented_integer_bounds("light", "light_brightness", 51.2, 78.9) == (52, 78)
    assert documented_integer_bounds("light", "light_brightness", 51.2, 51.8) == (50, 1000)
    assert documented_integer_bounds(None, "vendor", 1.2, 1.8) == (1, 2)
    assert narrowed_bounds(None, "vendor", -3.3, 1.2) == (-3.3, 1.2)
