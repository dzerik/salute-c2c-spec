"""AUTO-GENERATED from schemas/sber_full_spec.json.

DO NOT EDIT BY HAND.  Regenerate with:

    python tools/codegen.py

Source: https://developers.sber.ru/docs/ru/smarthome/c2c
Spec generated at: 2026-12-20T14:11:19.615542+00:00
"""

from __future__ import annotations

VALUE_TYPES: frozenset[str] = frozenset({"BOOL", "COLOUR", "ENUM", "FLOAT", "INTEGER", "STRING"})
"""Every value type the ``value`` structure may declare.

Source: the ``type`` row of
developers.sber.ru/docs/ru/smarthome/c2c/value — "Может
принимать значение: FLOAT, INTEGER, STRING, BOOL, ENUM,
COLOUR"."""


VALUE_FIELD_BY_TYPE: dict[str, str] = {
    "BOOL": "bool_value",
    "COLOUR": "colour_value",
    "ENUM": "enum_value",
    "FLOAT": "float_value",
    "INTEGER": "integer_value",
    "STRING": "string_value",
}
"""Value type → the payload key that carries it.

Use the field for the declared type. For example, an INTEGER uses
``integer_value``. A default value may be omitted under proto3 rules."""


VALUE_FIELD_JSON_TYPES: dict[str, str] = {
    "bool_value": "boolean",
    "colour_value": "colour",
    "enum_value": "string",
    "float_value": "number",
    "integer_value": "string",
    "string_value": "string",
}
"""Payload key → the JSON type Sber documents for it.

The one that matters is ``integer_value: "string"`` — Sber words
it "целочисленное значение long, записанное в виде строки", so an
INTEGER must go on the wire quoted.  ``float_value`` is
``number``, which settles the contradiction in the examples: two
function pages show a FLOAT quoted, and those examples are
wrong."""


COLOUR_COMPONENT_RANGES: dict[str, tuple[int, int]] = {
    "h": (0, 360),
    "s": (0, 1000),
    "v": (100, 1000),
}
"""Inclusive HSV bounds of ``colour_value``.

The documented lower bound for brightness (``v``) is 100."""


ALLOWED_VALUES_TYPES: frozenset[str] = frozenset({"ENUM", "FLOAT", "INTEGER"})
"""The only types an ``allowed_values`` entry may declare.

Source: developers.sber.ru/docs/ru/smarthome/c2c/allowed_values —
"Структура может использоваться только в описании функций,
которые принимают значения (value) в одном из следующих типов".
COLOUR is *not* among them, so an ``allowed_values`` entry for a
colour feature is malformed however harmless it looks."""
