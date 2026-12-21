"""Strict boundaries preserve raw payloads and nested error locations."""

import pytest

pytest.importorskip("pydantic")
from pydantic import ValidationError

from salute_c2c_spec.sber_models import SberConfigPayload, SberStatusPayload


def test_wrong_type_has_exact_path():
    value = {"type": "FLOAT", "float_value": "0.205"}
    data = {"devices": {"air": {"states": [{"key": "hcho_float", "value": value}]}}}
    with pytest.raises(ValidationError) as err:
        SberStatusPayload.model_validate(data, strict=True)
    assert err.value.errors()[0]["loc"] == ("devices", "air", "states", 0, "value", "float_value")
    assert value["float_value"] == "0.205"
    value["float_value"] = 0.205
    SberStatusPayload.model_validate(data, strict=True)


def test_illegal_descriptor_is_distinct_from_absent_model():
    device = {"id": "switch.1", "name": "Lamp"}
    data = {"devices": [device]}
    with pytest.raises(ValidationError) as err:
        SberConfigPayload.model_validate(data, strict=True)
    assert err.value.errors()[0]["loc"] == ("devices", 0, "model")
    assert err.value.errors()[0]["type"] == "missing"
    device["model"] = {"id": "relay", "category": "relay", "features": ["on_off"]}
    with pytest.raises(ValidationError) as err:
        SberConfigPayload.model_validate(data, strict=True)
    assert err.value.errors()[0]["loc"] == ("devices", 0, "model", "features")
    assert err.value.errors()[0]["type"] == "value_error"
    device["model"]["features"].append("online")
    SberConfigPayload.model_validate(data, strict=True)
