"""Compare two complete snapshots, including examples, labels and structure rules."""

import argparse
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def _text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def differences(before: Any, after: Any, path: str = "") -> Iterator[str]:
    """Report each changed field by name. Ignore only the crawl timestamp."""
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            if not path and key == "generated_at":
                continue
            field = f"{path}.{key}" if path else key
            if key not in after:
                yield f"- {field} = {_text(before[key])}"
            elif key not in before:
                yield f"+ {field} = {_text(after[key])}"
            else:
                yield from differences(before[key], after[key], field)
    elif _text(before) != _text(after):
        yield f"- {path} = {_text(before)}"
        yield f"+ {path} = {_text(after)}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    changed = False
    for line in differences(json.loads(args.before.read_text()), json.loads(args.after.read_text())):
        print(line)
        changed = True
    return int(changed)


if __name__ == "__main__":
    raise SystemExit(main())
