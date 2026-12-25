"""The wheel owns the C2C snapshot. Integrations never receive generators."""

from pathlib import Path

from salute_c2c_spec import CATEGORIES, tables


def test_gateway_identification_uses_the_same_categories():
    assert set(CATEGORIES) == set(tables.CATEGORY_REFERENCE_FEATURES)


def test_only_the_spec_project_generates_protocol_tables():
    root = Path(__file__).parents[1]
    assert not (root / "tools/sync_bridge.py").exists()
    assert "BRIDGE_BUILD" not in (root / "tools/codegen.py").read_text()
    workflow = (root / ".github/workflows/ci.yml").read_text()
    assert "tools/codegen.py --check" in workflow
    assert "fetch_sber_schemas.py" not in workflow
    assert "python -m zipfile -e" in workflow
    assert "cmp schemas/sber_full_spec.json" in workflow
