"""C2C wire contract for the optional strict models and their public builders."""

import json
from copy import deepcopy

import pytest

pytest.importorskip("pydantic")
from pydantic import ValidationError

from salute_c2c_spec import sber_models as model


@pytest.mark.parametrize(
    ("kind", "raw", "expected"),
    [
        ("BOOL", False, {"bool_value": False}),
        ("STRING", 42, {"string_value": "42"}),
        ("INTEGER", 120, {"integer_value": "120"}),
        ("INTEGER", True, {"integer_value": "1"}),
        ("INTEGER", "-3.8", {"integer_value": "-3"}),
        ("FLOAT", "1.25", {"float_value": 1.25}),
        ("ENUM", "white", {"enum_value": "white"}),
        ("COLOUR", ("360", 0, 100), {"colour_value": {"h": 360, "s": 0, "v": 100}}),
        ("COLOUR", [0, 1000, 1000], {"colour_value": {"h": 0, "s": 1000, "v": 1000}}),
        ("COLOUR", {"h": 5, "s": 10, "v": 500}, {"colour_value": {"h": 5, "s": 10, "v": 500}}),
    ],
)
def test_typed_wire_values_round_trip_without_coercion(kind, raw, expected):
    value = model.make_typed_value(kind, raw)
    assert value == {"type": kind, **expected}
    parsed = model.SberValue.model_validate(value, strict=True)
    assert parsed.model_dump(exclude_none=True) == value


@pytest.mark.parametrize(
    ("kind", "raw", "reason"),
    [
        ("FLOAT", object(), "number"),
        ("FLOAT", "nan", "finite"),
        ("INTEGER", "not a number", "numeric"),
        ("INTEGER", float("inf"), "finite"),
        ("COLOUR", {"h": 0}, "missing"),
        ("COLOUR", [1, 2], "3-item"),
        ("UNKNOWN", 0, "unknown"),
    ],
)
def test_builders_reject_incomplete_and_non_finite_values(kind, raw, reason):
    with pytest.raises(ValueError, match=reason):
        model.make_typed_value(kind, raw)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("BOOL", {"bool_value": False}),
        ("INTEGER", {"integer_value": "0"}),
        ("FLOAT", {"float_value": 0.0}),
        ("ENUM", {"enum_value": ""}),
        ("STRING", {"string_value": ""}),
        ("COLOUR", {"colour_value": {"h": 0, "s": 0, "v": 0}}),
        ("FUTURE", {}),
    ],
)
def test_proto_defaults_do_not_mutate_input(kind, expected):
    raw = {"type": kind}
    assert model.normalize_sber_value(raw) == {"type": kind, **expected}
    assert raw == {"type": kind}


def test_normalization_preserves_partial_colour_and_explicit_values():
    partial = {"type": "COLOUR", "colour_value": {"v": 900}}
    normalized = model.normalize_sber_value(partial)
    assert normalized == {"type": "COLOUR", "colour_value": {"h": 0, "s": 0, "v": 900}}
    assert partial["colour_value"] == {"v": 900}
    for wire in [normalized, {"type": "BOOL", "bool_value": True}]:
        assert model.normalize_sber_value(wire) == wire


def test_catalogue_builds_state_and_unknown_features_require_explicit_value():
    assert model.make_state_for("light_brightness", 650) == {
        "key": "light_brightness",
        "value": {"type": "INTEGER", "integer_value": "650"},
    }
    with pytest.raises(ValueError, match="catalogue"):
        model.make_value_for("vendor_setting", 1)
    value = {"type": "STRING", "string_value": "custom"}
    assert model.make_state("vendor_setting", value) == {"key": "vendor_setting", "value": value}


@pytest.mark.parametrize(
    ("key", "given", "expected"),
    [
        ("on_off", {"type": "BOOL", "bool_value": True}, {"type": "BOOL", "bool_value": True}),
        ("hcho_float", {"type": "INTEGER", "integer_value": "1"}, {"type": "FLOAT", "float_value": 1.0}),
        ("hvac_temp_set", {"type": "FLOAT", "float_value": 23.0}, {"type": "INTEGER", "integer_value": "23"}),
        ("source", {"type": "STRING", "string_value": "hdmi1"}, {"type": "ENUM", "enum_value": "hdmi1"}),
    ],
)
def test_state_rewraps_compatible_families_without_changing_original(key, given, expected):
    original = deepcopy(given)
    assert model.make_state(key, given) == {"key": key, "value": expected}
    assert given == original


@pytest.mark.parametrize("given", [{"type": "INTEGER", "integer_value": "bad"}, {"type": "BOOL", "bool_value": False}])
def test_failed_recast_preserves_diagnostics_and_strict_validation_rejects_it(given, caplog):
    state = model.make_state("hcho_float", given)
    assert state["value"] == given
    assert "cannot be converted" in caplog.text
    with pytest.raises(ValidationError):
        model.SberState.model_validate(state, strict=True)


@pytest.mark.parametrize(("h", "s", "v", "component"), [(-1, 0, 500, "h"), (360, 1001, 500, "s"), (1, 1, 99, "v")])
def test_colour_errors_identify_component(h, s, v, component):
    with pytest.raises(ValidationError, match=f"colour_value[.]{component}"):
        model.SberValue.model_validate(model.make_colour_value(h, s, v), strict=True)


def test_command_and_status_have_the_same_strict_value_shape():
    payload = {"devices": {"lamp": {"states": [model.make_state_for("on_off", True)]}}}
    assert model.validate_status_payload(payload)
    model.SberCommandPayload.model_validate(payload, strict=True)
    payload["devices"]["lamp"]["states"][0]["value"]["integer_value"] = "1"
    assert not model.validate_status_payload(payload)
    with pytest.raises(ValidationError, match="integer_value"):
        model.SberCommandPayload.model_validate(payload, strict=True)


@pytest.fixture
def light():
    return {
        "id": "lamp",
        "name": "Reading",
        "model": {
            "id": "a",
            "category": "light",
            "features": ["online", "on_off", "light_mode", "light_brightness"],
            "allowed_values": {
                "light_mode": {"type": "ENUM", "enum_values": {"values": ["white", "colour"]}},
                "light_brightness": {"type": "INTEGER", "integer_values": {"min": "50", "max": "1000", "step": "10"}},
            },
        },
    }


def test_config_accepts_feature_limits_and_rejects_unknown_enumerations(light):
    original = deepcopy(light)
    assert model.validate_device(light) == (True, "")
    assert model.validate_config_payload({"devices": [light]})
    assert light == original
    light["model"]["allowed_values"]["light_mode"]["enum_values"]["values"].append("rainbow")
    ok, reason = model.validate_device(light)
    assert not ok and "rainbow" in reason and len(reason) <= 500
    assert not model.validate_config_payload({"devices": [light]})


def test_descriptor_rejects_limits_for_undeclared_keys_and_missing_online(light):
    light["model"]["features"].remove("light_mode")
    with pytest.raises(ValidationError, match="keys not in features"):
        model.SberDevice.model_validate(light, strict=True)
    light["model"]["allowed_values"] = None
    light["partner_meta"] = None
    assert model.validate_device(light) == (True, "")
    light["model"]["features"].remove("online")
    with pytest.raises(ValidationError, match="VR-010"):
        model.SberDevice.model_validate(light, strict=True)


def test_partner_metadata_limit_includes_json_structure(light):
    meta = {"data": ""}
    meta["data"] = "a" * (1024 - len(json.dumps(meta)))
    light["partner_meta"] = meta
    assert model.validate_device(light) == (True, "")
    meta["data"] += "a"
    assert "VR-003" in model.validate_device(light)[1]


def test_category_rules_distinguish_unsupported_and_standalone_sensors(light):
    assert model.missing_obligatory_features("sensor_temp", {"online"}) == set()
    assert model.missing_obligatory_features("relay", {"online"}) == {"on_off"}
    assert model.unknown_features_for_category("relay", {"online", "light_mode"}) == {"light_mode"}
    assert model.missing_obligatory_features("custom", set()) == set()
    assert model.unknown_features_for_category("custom", {"vendor"}) == set()
    assert model.validate_category_compliance(light) == []
    light["model"]["features"].remove("on_off")
    light["model"]["features"].remove("light_mode")
    missing, extra = model.validate_category_compliance(light)
    assert "on_off" in missing and "light_mode" in extra
    assert model.validate_category_compliance({"model": {"category": "custom"}}) == []


def test_validation_helpers_keep_partner_metadata_private(caplog):
    marker = "private-example-only"
    device = {"partner_meta": {"token": marker}}

    ok, reason = model.validate_device(device)
    assert not ok and reason
    assert marker not in reason
    assert not model.validate_config_payload({"devices": [device]})
    assert not model.validate_status_payload({"devices": [device]})
    assert marker not in caplog.text
    assert len(caplog.records) == 2
    assert all(record.exc_info is None for record in caplog.records)
