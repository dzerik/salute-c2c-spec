"""Public state and device validation as consumed by adapters and their UI."""

import pytest

from salute_c2c_spec import validate_device_descriptor, validate_publish


def state(key, value):
    return {"key": key, "value": value}


def switch(key, flag):
    return state(key, {"type": "BOOL", "bool_value": flag})


@pytest.mark.parametrize(
    ("key", "value", "message", "suffix"),
    [
        ("light_brightness", None, "value_not_an_object", ()),
        ("online", {}, "value_missing_type", ("type",)),
        ("vendor", {"type": "FUTURE"}, "value_unknown_type", ("type",)),
        ("online", {"type": "BOOL", "integer_value": "3"}, "value_foreign_fields", ("integer_value",)),
        (
            "light_brightness",
            {"type": "INTEGER", "integer_value": 400},
            "value_integer_must_be_string",
            ("integer_value",),
        ),
        ("online", {"type": "INTEGER", "integer_value": "1"}, "type_mismatch", ("type",)),
        ("light_mode", {"type": "ENUM", "enum_value": "rainbow"}, "state_unknown_enum", ("enum_value",)),
        ("light_brightness", {"type": "INTEGER", "integer_value": "49"}, "value_out_of_range", ("integer_value",)),
        ("hcho_float", {"type": "FLOAT", "float_value": 2.0}, "value_out_of_range", ("float_value",)),
    ],
)
def test_invalid_state_points_at_original_index_and_payload_field(key, value, message, suffix):
    (issue,) = validate_publish(entity_id="device", category=None, states=[{}, state(key, value)])
    assert issue.message_key == message
    assert issue.key == key
    assert issue.path == ("states", 1, "value", *suffix)


@pytest.mark.parametrize(
    ("raw", "kind"),
    [("false", "string"), (0, "number"), (None, "null"), ({}, "colour"), ([], "array"), ((), "unknown")],
)
def test_bool_is_not_coerced_and_reports_actual_json_kind(raw, kind):
    (issue,) = validate_publish(entity_id="relay", category=None, states=[switch("online", raw)])
    assert issue.message_key == "value_wrong_json_type"
    assert issue.details["actual"] == kind
    assert issue.details["expected"] == "boolean"


def test_invalid_integer_payload_has_no_spurious_range_error():
    (issue,) = validate_publish(
        entity_id="device",
        category=None,
        states=[
            state("temperature", {"type": "INTEGER", "integer_value": []}),
            state("temperature", {"type": "INTEGER"}),
        ],
    )
    assert issue.message_key == "value_integer_must_be_string"


def test_colour_errors_identify_each_outlying_component_and_its_limits():
    values = [
        {"h": 0, "s": 0, "v": 100},
        {"h": 360, "s": 1000, "v": 1000},
        {"h": 361, "s": -1, "v": 99},
    ]
    issues = validate_publish(
        entity_id="lamp",
        category=None,
        states=(state("light_colour", {"type": "COLOUR", "colour_value": value}) for value in values),
    )
    assert [issue.path for issue in issues] == [
        ("states", 2, "value", "colour_value", component) for component in ("h", "s", "v")
    ]
    assert all(issue.message_key == "colour_component_out_of_range" for issue in issues)
    assert [(issue.details["min"], issue.details["max"]) for issue in issues] == [(0, 360), (0, 1000), (100, 1000)]


def test_partial_colour_and_known_enum_are_valid_when_light_is_on():
    states = [
        switch("online", True),
        switch("on_off", True),
        state("light_colour", {"type": "COLOUR", "colour_value": {"h": 180}}),
        state("light_mode", {"type": "ENUM", "enum_value": "colour"}),
    ]
    assert not validate_publish(entity_id="lamp", category="light", states=states)


def test_model_and_state_errors_have_distinct_locations():
    issues = validate_publish(
        entity_id="switch", category="relay", declared_features=["on_off", "vendor"], states=[switch("extra", True)]
    )
    assert {(i.key, i.message_key, i.path) for i in issues} == {
        ("online", "obligatory_not_declared", ("model", "features")),
        ("on_off", "obligatory_not_published", ("states",)),
        ("vendor", "feature_unknown_for_category_model", ("model", "features")),
        ("extra", "feature_unknown_for_category_state", ("states", 0, "key")),
        ("extra", "state_not_declared", ("states", 0, "key")),
    }


@pytest.mark.parametrize(
    ("flags", "missing"),
    [
        ({"online": True, "on_off": True}, {"light_brightness", "light_mode"}),
        ({"online": True, "on_off": False}, {"light_mode"}),
        ({"online": False, "on_off": True}, set()),
    ],
)
def test_completeness_accounts_for_off_and_offline_lights(flags, missing):
    issues = validate_publish(
        entity_id="lamp",
        category="light",
        declared_features=[*flags, "light_mode", "light_brightness"],
        check_completeness=True,
        states=[switch(key, value) for key, value in flags.items()],
    )
    assert {issue.key for issue in issues} == missing
    assert all(issue.type == "declared_not_published" and issue.severity == "warning" for issue in issues)


def test_absent_power_flags_do_not_silence_missing_states():
    (issue,) = validate_publish(
        entity_id="device", category=None, states=[], declared_features=["light_brightness"], check_completeness=True
    )
    assert (issue.type, issue.key) == ("declared_not_published", "light_brightness")


@pytest.mark.parametrize("position", [None, "open_percentage", "open_set"])
def test_curtain_model_needs_one_position_feature(position):
    features = ["online", "open_state"]
    if position:
        features.append(position)
    issues = validate_publish(
        entity_id="curtain", category="curtain", scope="model", states=[], declared_features=features
    )
    if position:
        assert not issues
    else:
        (issue,) = issues
        assert (issue.type, issue.path) == ("missing_conditional", ("model", "features"))
        assert issue.details["expected_any_of"] == ["open_percentage", "open_set"]


DEVICE = {"id": "lamp", "name": "Reading", "default_name": "Light"}


def test_descriptor_accepts_reference_or_reports_missing_model():
    assert not validate_device_descriptor({**DEVICE, "model_id": "catalogue-id"})
    (issue,) = validate_device_descriptor(DEVICE)
    assert (issue.message_key, issue.path) == ("device_missing_model", ("model",))


def test_descriptor_nests_model_fields_and_keeps_legacy_diagnostic_payload():
    issues = validate_device_descriptor({"id": "lamp", "name": "", "model": {"category": "light", "features": []}})
    assert {i.path for i in issues if i.type == "missing_required_field"} == {
        ("name",),
        ("default_name",),
        ("model", "features"),
        ("model", "id"),
        ("model", "manufacturer"),
        ("model", "model"),
    }
    issue = next(i for i in issues if i.path == ("model", "manufacturer"))
    payload = issue.as_dict()
    assert "path" not in payload
    assert payload["category"] == "light"
    assert payload["entity_id"] == "lamp"
    assert payload["details"] == {"scope": "model", "field": "manufacturer"}
    payload["details"].clear()
    assert issue.details["field"] == "manufacturer"


def test_descriptor_includes_all_limit_errors_even_after_a_malformed_entry():
    model = {
        "id": "a",
        "manufacturer": "Acme",
        "model": "lamp",
        "category": "light",
        "features": ["online", "on_off", "light_mode", "light_brightness"],
        "allowed_values": {
            "light_brightness": {"type": ["INTEGER"], "integer_values": {}},
            "light_mode": {"type": "ENUM", "enum_values": {"values": ["white", "colour", "rainbow"]}},
        },
    }
    issues = validate_device_descriptor({**DEVICE, "model": model})
    assert [(i.message_key, i.path) for i in issues] == [
        ("allowed_values_bad_type", ("model", "allowed_values", "light_brightness")),
        ("allowed_values_unknown_enum", ("model", "allowed_values", "light_mode")),
    ]


def test_partner_metadata_limit_counts_json_characters_including_quotes():
    descriptor = {**DEVICE, "model_id": "a"}
    assert not validate_device_descriptor({**descriptor, "partner_meta": "я" * 1022})
    (issue,) = validate_device_descriptor({**descriptor, "partner_meta": "я" * 1023})
    assert (issue.type, issue.path) == ("partner_meta_too_long", ("partner_meta",))
    assert issue.details == {"size": 1025, "max": 1024}


def test_non_serializable_metadata_does_not_hide_descriptor_errors():
    (issue,) = validate_device_descriptor({**DEVICE, "partner_meta": object()})
    assert issue.message_key == "device_missing_model"


@pytest.mark.parametrize("scope", ["state", "model"])
def test_unknown_category_still_validates_supplied_states(scope):
    issues = validate_publish(
        entity_id="test",
        category="unknown",
        states=[switch("online", 42)],
        scope=scope,
    )
    assert [(issue.type, issue.path) for issue in issues] == [("value_shape", ("states", 0, "value", "bool_value"))]
