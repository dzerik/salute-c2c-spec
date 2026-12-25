"""Diagnostics for model-level limits on features in the C2C contract."""

import pytest

from salute_c2c_spec import validate_publish


def model_issues(key, spec):
    issues = validate_publish(entity_id="device-1", category=None, states=[], scope="model", allowed_values={key: spec})
    for issue in issues:
        assert issue.key == key
        assert issue.path == ("model", "allowed_values", key)
    return issues


@pytest.mark.parametrize("declared", [["INTEGER"], {"name": "INTEGER"}])
def test_malformed_limit_type_does_not_abort_model_validation(declared):
    (issue,) = model_issues("light_brightness", {"type": declared, "integer_values": {"min": "100"}})
    assert issue.message_key == "allowed_values_bad_type"
    assert issue.details["declared"] == declared


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ({"type": "BOOL"}, "allowed_values_inert"),
        ({"type": "BOOL", "integer_values": {}}, "allowed_values_bad_type"),
        ({"type": "INTEGER", "float_values": {}}, "allowed_values_wrong_block"),
        ({"type": "FLOAT", "float_values": {}}, "allowed_values_type_mismatch"),
    ],
)
def test_invalid_limit_block_identifies_the_problem(spec, message):
    (issue,) = model_issues("light_brightness", spec)
    assert issue.message_key == message


@pytest.mark.parametrize(
    ("key", "spec"),
    [
        ("light_brightness", None),
        ("light_brightness", {"type": "INTEGER"}),
        ("light_brightness", {"type": "INTEGER", "integer_values": {"min": "50", "max": "1000"}}),
        ("light_brightness", {"type": "INTEGER", "integer_values": {"min": "100", "max": "900"}}),
        ("source", {"type": "ENUM", "enum_values": {"values": ["hdmi1"]}}),
        ("source", {"type": "ENUM", "enum_values": {}}),
        ("light_mode", {"type": "ENUM", "enum_values": {"values": ["white", "colour"]}}),
        ("vendor_level", {"type": "INTEGER", "integer_values": {"min": "-1"}}),
    ],
)
def test_permitted_or_absent_limits_do_not_trigger_warnings(key, spec):
    assert not model_issues(key, spec)


@pytest.mark.parametrize(
    ("bounds", "low", "high"),
    [
        ({"min": "49"}, 49, None),
        ({"max": "1001"}, None, 1001),
        ({"min": "0", "max": "1200"}, 0, 1200),
        ({"min": "invalid", "max": "1001"}, None, 1001),
    ],
)
def test_widening_either_bound_reports_declared_and_documented_limits(bounds, low, high):
    (issue,) = model_issues("light_brightness", {"type": "INTEGER", "integer_values": bounds})
    assert (issue.type, issue.severity) == ("allowed_values_widened", "warning")
    assert issue.details == {"declared_min": low, "declared_max": high, "min": 50, "max": 1000}


def test_enum_reports_both_an_unknown_option_and_omission_of_a_standard_option():
    issues = model_issues("light_mode", {"type": "ENUM", "enum_values": {"values": ["white", "rainbow"]}})
    assert {issue.message_key: issue.severity for issue in issues} == {
        "allowed_values_unknown_enum": "error",
        "allowed_values_narrowing_unconfirmed": "warning",
    }
    (error,) = [issue for issue in issues if issue.severity == "error"]
    assert error.details["sent"] == ["rainbow"]


def test_narrowing_a_float_range_without_documented_support_warns():
    (issue,) = model_issues("hcho_float", {"type": "FLOAT", "float_values": {"max": 1.5}})
    assert (issue.message_key, issue.severity) == ("allowed_values_narrowing_unconfirmed", "warning")
