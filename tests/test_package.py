"""Проверка установленного пакета вне исходного дерева и Home Assistant."""

import subprocess
import sys


def test_standalone_import() -> None:
    script = """
import sys
from importlib.metadata import distribution
from importlib.resources import files

import salute_c2c_spec

assert distribution("salute-c2c-spec").metadata["Name"] == "salute-c2c-spec"
assert files(salute_c2c_spec).joinpath("py.typed").is_file()
from salute_c2c_spec import CATEGORIES, FEATURES, validate_publish
assert len(CATEGORIES) == 29 and len(FEATURES) == 96
assert validate_publish(entity_id="test", category=None, states=[]) == []
assert "pydantic" not in sys.modules
assert "custom_components" not in sys.modules
assert "homeassistant" not in sys.modules
"""
    subprocess.run([sys.executable, "-I", "-c", script], check=True)
