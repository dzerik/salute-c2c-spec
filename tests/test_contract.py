import json
from copy import deepcopy

import pytest

from salute_c2c_spec import tables, validate_device_descriptor, validate_publish
from tools import codegen


@pytest.fixture
def spec():
    return json.loads(codegen.SPEC_FILE.read_text())


@pytest.mark.parametrize("key", ["hcho_float", "tvoc_float"])
def test_quoted_example_is_never_an_outbound_float(key, spec):
    sample = spec["functions"][key]["state_example"]
    assert sample["value"]["float_value"] == "0.205"
    rows = [{"key": "online", "value": {"type": "BOOL", "bool_value": True}}, sample]
    issues = validate_publish(entity_id="air", category="sensor_air", states=rows)
    assert [(i.path, i.type, i.details.get("expected")) for i in issues] == [
        (("states", 1, "value", "float_value"), "value_shape", "number")
    ]
    assert "path" not in issues[0].as_dict()
    sample["value"]["float_value"] = 0.205
    assert validate_publish(entity_id="air", category="sensor_air", states=rows) == []


def test_model_requirements_and_reasons():
    model = {"id": "button", "category": "scenario_button", "manufacturer": "Acme", "features": ["online"]}
    descriptor = {"id": "x", "name": "x", "default_name": "x", "model": model}
    issues = validate_device_descriptor(descriptor)
    assert [(i.type, i.path) for i in issues] == [
        ("missing_required_field", ("model", "model")),
        ("missing_conditional", ("model", "features")),
    ]
    assert "button_1_event" in issues[1].details["expected_any_of"]
    model["model"] = "B"
    model["features"].append("button_1_event")
    assert validate_device_descriptor(descriptor) == []


def test_unknown_enum_and_invalid_type_have_different_paths(spec):
    sample = spec["functions"]["source"]["state_example"]
    assert sample["value"]["enum_value"] == "HDMI1"
    assert "hdmi1" in tables.FEATURE_ENUM_VALUES["source"]
    issues = validate_publish(
        entity_id="tv", category=None, states=[sample, {"key": "source", "value": {"type": "BOOL"}}]
    )
    assert [(i.type, i.path) for i in issues] == [
        ("unknown_enum_value", ("states", 0, "value", "enum_value")),
        ("type_mismatch", ("states", 1, "value", "type")),
    ]
    assert tables.ENUM_EXAMPLE_ONLY_VALUES == {"reject_call": "reject", "unlock": "unlock"}
    assert tables.ENUM_EXAMPLE_ONLY_VALUES.keys().isdisjoint(tables.FEATURE_ENUM_VALUES)


def test_same_size_replacement_is_visible_by_name(spec):
    from tools.diff_spec import differences

    updated = deepcopy(spec)
    updated["generated_at"] = "tomorrow"
    assert list(differences(spec, updated)) == []
    fn = updated["functions"]["source"]
    fn["enum_values"][0] = "hdmi4"
    fn["enum_descriptions"]["hdmi4"] = fn["enum_descriptions"].pop("hdmi1")
    updated["categories"]["sensor_air"]["conditional_any_of"][0][0] = "new"
    diff = "\n".join(differences(spec, updated))
    assert "functions.source.enum_values" in diff and "hdmi4" in diff and "hdmi1" in diff
    assert "functions.source.enum_descriptions.hdmi1" in diff
    assert "categories.sensor_air.conditional_any_of" in diff and "new" in diff


def test_packaged_reference_matches_every_category_edge(spec):
    from salute_c2c_spec import CATEGORIES, FEATURES, GENERATED_AT, SOURCE

    assert (SOURCE, GENERATED_AT) == (spec["source"], spec["generated_at"])
    assert CATEGORIES.keys() == spec["categories"].keys()
    assert FEATURES.keys() == spec["functions"].keys()
    for category, rule in CATEGORIES.items():
        raw = spec["categories"][category]
        assert rule.features == set(raw["all_features"])
        assert rule.required == set(raw["obligatory"])
        assert rule.conditional == set(raw["conditional"])
        assert rule.any_of == tuple(map(frozenset, raw["conditional_any_of"]))
        for key in rule.features:
            f = FEATURES[key]
            assert f.type == tables.FEATURE_TYPES[key]
            assert f.usage == tables.FEATURE_USAGE_MODES[key]
            assert f.bounds == tables.FEATURE_RANGES.get(key)
            assert f.step == tables.FEATURE_STEPS.get(key)
            assert f.values == tables.FEATURE_ENUM_VALUES.get(key, frozenset())
            assert f.example == tables.ENUM_EXAMPLE_ONLY_VALUES.get(key)
            assert f.narrowing == tables.FEATURE_NARROWING.get(key)
