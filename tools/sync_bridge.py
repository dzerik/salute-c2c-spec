"""Install the C2C sources in a standalone Bridge checkout. No runtime package import."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src/salute_c2c_spec"
DOMAIN = "sber_mqtt_bridge"


def render(path: Path) -> bytes:
    text = path.read_text(encoding="utf-8").replace("from .ranges import", "from ._mapper_ranges import")
    shebang = ""
    if text.startswith("#!"):
        line, text = text.split("\n", 1)
        shebang = line + "\n"
    return (
        shebang + f"# Generated from salute-c2c-spec/{path.relative_to(ROOT)} by tools/sync_bridge.py.\n" + text
    ).encode()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", required=True, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.bridge
    dest = root / "custom_components" / DOMAIN
    manifest = dest / "manifest.json"
    if not manifest.is_file() or json.loads(manifest.read_text()).get("domain") != DOMAIN:
        parser.error(f"Missing integration at {dest}")
    outputs = {
        dest / "_c2c_validation.py": render(PACKAGE / "validation.py"),
        dest / "sber_models.py": render(PACKAGE / "sber_models.py"),
        dest / "_mapper_ranges.py": render(PACKAGE / "ranges.py"),
    }
    for name in ("codegen.py", "fetch_sber_schemas.py"):
        outputs[root / "tools" / name] = render(ROOT / "tools" / name)
    # The cache fingerprints the local scraper, so it remains checkout-specific.
    for name in ("sber_schemas.json", "sber_full_spec.json"):
        outputs[root / "tests/hacs/__snapshots__" / name] = (ROOT / "schemas" / name).read_bytes()
    stale = []
    for path, data in outputs.items():
        if path.is_file() and path.read_bytes() == data:
            continue
        if args.check:
            stale.append(str(path))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    if stale:
        raise SystemExit("Outdated C2C files: " + ", ".join(stale))


if __name__ == "__main__":
    main()
