"""Offline C2C catalogue and validators. Optional strict models live in sber_models."""

from . import _generated as tables
from .spec import CATEGORIES, COLOUR_RANGES, FEATURES, GENERATED_AT, SOURCE, CategorySpec, FeatureSpec
from .validation import ValidationIssue, validate_device_descriptor, validate_publish

__all__ = [
    "CATEGORIES",
    "COLOUR_RANGES",
    "FEATURES",
    "GENERATED_AT",
    "SOURCE",
    "CategorySpec",
    "FeatureSpec",
    "ValidationIssue",
    "tables",
    "validate_device_descriptor",
    "validate_publish",
]
