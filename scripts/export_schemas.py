"""Export a JSON Schema for every contract model to docs/schemas/<ClassName>.json.

Source of truth: backend/app/contracts.py (owned by the Core session). Run from the repo root:

    uv run --project backend python scripts/export_schemas.py           # write / refresh
    uv run --project backend python scripts/export_schemas.py --check   # exit 1 if out of date

Files are UTF-8 with "\\n" newlines. A .json file whose model no longer exists is deleted.
The check ignores CRLF vs LF, so a Windows checkout with core.autocrlf still passes.
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
SCHEMAS_DIR = REPO_ROOT / "docs" / "schemas"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import contracts  # noqa: E402  (needs backend/ on sys.path first)


def contract_models() -> dict[str, type[contracts.Model]]:
    """Every pydantic model defined in app.contracts (the shared base class Model excluded)."""
    models: dict[str, type[contracts.Model]] = {}
    for name, obj in vars(contracts).items():
        if (
            inspect.isclass(obj)
            and issubclass(obj, contracts.Model)
            and obj is not contracts.Model
            and obj.__module__ == contracts.__name__
        ):
            models[name] = obj
    return dict(sorted(models.items()))


def render(model: type[contracts.Model]) -> str:
    return json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n"


def expected_files() -> dict[str, str]:
    """file name -> exact file content."""
    return {f"{name}.json": render(model) for name, model in contract_models().items()}


def _rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def check() -> list[str]:
    """Out-of-date files in docs/schemas/ (missing, changed or stale). Empty list = up to date."""
    expected = expected_files()
    problems: list[str] = []
    for file_name, text in expected.items():
        path = SCHEMAS_DIR / file_name
        if not path.is_file():
            problems.append(f"{_rel(path)} (missing)")
        elif _read(path) != text:
            problems.append(f"{_rel(path)} (out of date)")
    if SCHEMAS_DIR.is_dir():
        for path in sorted(SCHEMAS_DIR.glob("*.json")):
            if path.name not in expected:
                problems.append(f"{_rel(path)} (stale: no model with that name)")
    return problems


def write() -> list[str]:
    """Write every schema (only files whose content changed) and delete stale ones."""
    SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)
    expected = expected_files()
    changed: list[str] = []
    for file_name, text in expected.items():
        path = SCHEMAS_DIR / file_name
        if not path.is_file() or _read(path) != text:
            path.write_bytes(text.encode("utf-8"))
            changed.append(f"wrote {_rel(path)}")
    for path in sorted(SCHEMAS_DIR.glob("*.json")):
        if path.name not in expected:
            path.unlink()
            changed.append(f"deleted {_rel(path)}")
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 and list the files if docs/schemas/ is out of date",
    )
    args = parser.parse_args(argv)

    if args.check:
        problems = check()
        if problems:
            print("docs/schemas/ is out of date with backend/app/contracts.py:")
            for line in problems:
                print(f"  {line}")
            print("Fix: uv run --project backend python scripts/export_schemas.py")
            return 1
        print(f"docs/schemas/ is up to date ({len(contract_models())} models).")
        return 0

    changed = write()
    for line in changed:
        print(line)
    print(f"{len(contract_models())} schemas in {_rel(SCHEMAS_DIR)}/ ({len(changed)} changed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
