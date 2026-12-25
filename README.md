# salute-c2c-spec

An offline Python catalogue and validator for the Sber Smart Home cloud-to-cloud
(C2C) protocol. Look up device categories, check feature values and validate
messages before sending them. The package includes a versioned snapshot of the
catalogue and generated Python tables. Validation works without network access.

## Installation

The base package requires Python 3.13 or later and has no runtime dependencies.

```bash
python -m pip install salute-c2c-spec
```

For Pydantic 2 models that validate complete messages, install the `models` extra.

```bash
python -m pip install "salute-c2c-spec[models]"
```

## Check a state update

```python
from salute_c2c_spec import CATEGORIES, FEATURES, tables, validate_publish

assert "hcho_float" in CATEGORIES["sensor_air"].features
assert FEATURES["hcho_float"].type == "FLOAT"
assert "hdmi1" in tables.FEATURE_ENUM_VALUES["source"]

states = [
    {"key": "online", "value": {"type": "BOOL", "bool_value": True}},
    {"key": "hcho_float", "value": {"type": "FLOAT", "float_value": "0.205"}},
]
issues = validate_publish(entity_id="air", category="sensor_air", states=states)
assert issues[0].path == ("states", 1, "value", "float_value")
assert issues[0].details["expected"] == "number"

states[1]["value"]["float_value"] = 0.205
assert not validate_publish(entity_id="air", category="sensor_air", states=states)
```

`validate_device_descriptor(device)` checks the device fields, allowed values
and required feature groups. Pass `declared_features` to `validate_publish` to
check states against a device's capabilities. Use `check_completeness=True`
for a full state response. Leave it off for partial updates.

With the `models` extra, import `SberConfigPayload` and `SberStatusPayload`
from `salute_c2c_spec.sber_models`. Call `model_validate(data, strict=True)`
to reject type coercion. Each entry in a Pydantic validation error's
`errors()` list includes the field path in `loc`.

## Catalogue updates

Each release uses a fixed snapshot of the
[Sber C2C documentation](https://developers.sber.ru/docs/ru/smarthome/c2c/functions).
Upgrade the package to pick up catalogue changes. The
[contributor guide](https://github.com/dzerik/salute-c2c-spec/blob/main/CONTRIBUTING.md)
explains how to collect schemas, inspect differences and regenerate the tables.

## License

This independent community project is distributed under the MIT license.
See the [license and source notices](https://github.com/dzerik/salute-c2c-spec/blob/main/LEGAL.md).
