import sys

import pytest

from tools import sync_bridge


@pytest.mark.parametrize("tool", ["codegen", "fetch_sber_schemas"])
def test_bridge_tools_are_standalone_and_drift_checked(tool, tmp_path, monkeypatch):
    import runpy
    from pathlib import Path

    dest = tmp_path / "custom_components/sber_mqtt_bridge"
    dest.mkdir(parents=True)
    (dest / "manifest.json").write_text('{"domain":"sber_mqtt_bridge"}')
    args = ["sync_bridge", "--bridge", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", args)
    sync_bridge.main()
    path = tmp_path / f"tools/{tool}.py"
    assert path.is_file()
    namespace = runpy.run_path(str(path))
    spec_key = "SPEC_FILE" if tool == "codegen" else "FULL_SPEC_FILE"
    assert Path(namespace[spec_key]) == tmp_path / "tests/hacs/__snapshots__/sber_full_spec.json"
    if tool == "codegen":
        assert namespace["OUTPUT_DIR"] == dest / "_generated"
    monkeypatch.setattr(sys, "argv", [*args, "--check"])
    sync_bridge.main()
    path.write_text("# stale")
    with pytest.raises(SystemExit, match=tool):
        sync_bridge.main()
