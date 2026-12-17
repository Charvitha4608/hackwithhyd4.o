"""backend/app/contracts.py and its mirrors must not drift apart.

Mirrors: frontend/src/contracts.ts (hand-written) and docs/schemas/*.json (generated).
If this fails, change the shape in ALL mirrors in one commit (docs/CONTRACTS.md, top).
"""

from __future__ import annotations

import importlib.util
import inspect
import re
import typing
from functools import cache
from types import ModuleType

import pytest

from app import contracts
from app.config import REPO_ROOT

TS_FILE = REPO_ROOT / "frontend" / "src" / "contracts.ts"
EXPORT_SCRIPT = REPO_ROOT / "scripts" / "export_schemas.py"

LITERAL_ALIASES = [
    "AppId", "TaskId", "Intent", "MemoryMode", "Colour", "Role", "EventType", "Helper",
    "Action", "ChipSource", "StepKind", "TaskSource", "TaskParam", "RecalledType",
    "ServiceState", "SafetyDecision", "SafetyRule", "SafetyKind", "ApprovalState",
    "SessionOutcome",
]
PATTERNS = [
    "ELEMENT_ID_PATTERN", "ELEMENT_REF_PATTERN", "SCREEN_ID_PATTERN",
    "SCREEN_PATTERN_PATTERN",
    "LINE_ID_PATTERN",
    "SLUG_PATTERN",
    "PAYEE_MASKED_PATTERN",
    "MENTAL_MODEL_ID_PATTERN",
]
#: non-regex constants that both sides must agree on
CONSTANTS = ["SECURE_SCREENS", "SECURE_ELEMENT_PREFIXES", "SOFT_LOCK_ALWAYS_ALLOWED", "NEW_PAYEE_SLOT"]

_INTERFACE_RE = re.compile(
    r"^export interface (\w+)(?:\s+extends\s+([\w\s,]+?))?\s*\{\n(.*?)^\}", re.M | re.S
)
_FIELD_RE = re.compile(r"^  (\w+)\??:\s", re.M)
_TYPE_ALIAS_RE = re.compile(r"^export type (\w+)\s*=(.*?);", re.M | re.S)
_REGEX_CONST_RE = re.compile(r"^export const (\w+_PATTERN)\s*=\s*/(.*)/[a-z]*;\s*$", re.M)
_CONST_RE = re.compile(r"^export const (\w+)(?::[^=]+)?\s*=\s*(\[[^\]]*\]|\"[^\"]*\");", re.M)


@cache
def ts_source() -> str:
    # normalise CRLF: a Windows checkout with core.autocrlf must parse the same way
    return TS_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")


@cache
def ts_interfaces() -> dict[str, tuple[list[str], set[str]]]:
    """interface name -> (parent names, own field names)."""
    out: dict[str, tuple[list[str], set[str]]] = {}
    for match in _INTERFACE_RE.finditer(ts_source()):
        name, extends, body = match.group(1), match.group(2), match.group(3)
        parents = [p.strip() for p in (extends or "").split(",") if p.strip()]
        out[name] = (parents, set(_FIELD_RE.findall(body)))
    return out


def ts_fields(name: str) -> set[str]:
    """Own fields plus every inherited field (interface X extends Y)."""
    parents, fields = ts_interfaces()[name]
    all_fields = set(fields)
    for parent in parents:
        all_fields |= ts_fields(parent)
    return all_fields


@cache
def ts_string_unions() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for match in _TYPE_ALIAS_RE.finditer(ts_source()):
        name, body = match.group(1), match.group(2)
        members = re.findall(r'"([^"]*)"', body)
        if members and re.fullmatch(r'[\s|]*("[^"]*"[\s|]*)+', body):
            out[name] = set(members)
    return out


def pydantic_models() -> dict[str, type[contracts.Model]]:
    return {
        name: obj
        for name, obj in vars(contracts).items()
        if inspect.isclass(obj)
        and issubclass(obj, contracts.Model)
        and obj is not contracts.Model
        and obj.__module__ == contracts.__name__
    }


def load_export_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("export_schemas", EXPORT_SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------


def test_ts_parser_sees_the_file() -> None:
    assert ts_interfaces(), f"no 'export interface' found in {TS_FILE}"
    assert ts_string_unions(), f"no string-union 'export type' found in {TS_FILE}"


@pytest.mark.parametrize("model_name", sorted(pydantic_models()))
def test_every_model_has_a_matching_ts_interface(model_name: str) -> None:
    interfaces = ts_interfaces()
    assert model_name in interfaces, (
        f"contracts.ts has no 'export interface {model_name}' (pydantic model in contracts.py)"
    )
    py_fields = set(pydantic_models()[model_name].model_fields)
    ts = ts_fields(model_name)
    only_py, only_ts = sorted(py_fields - ts), sorted(ts - py_fields)
    assert not only_py and not only_ts, (
        f"{model_name} drifted: only in contracts.py {only_py}; only in contracts.ts {only_ts}"
    )


def test_no_ts_only_interfaces() -> None:
    extra = sorted(set(ts_interfaces()) - set(pydantic_models()))
    assert not extra, f"contracts.ts interfaces with no pydantic model in contracts.py: {extra}"


@pytest.mark.parametrize("alias", LITERAL_ALIASES)
def test_literal_unions_match(alias: str) -> None:
    py_members = set(typing.get_args(getattr(contracts, alias)))
    unions = ts_string_unions()
    assert alias in unions, f"contracts.ts has no string-union 'export type {alias} = ...'"
    ts_members = unions[alias]
    assert py_members == ts_members, (
        f"{alias} drifted: only in contracts.py {sorted(py_members - ts_members)}; "
        f"only in contracts.ts {sorted(ts_members - py_members)}"
    )


@pytest.mark.parametrize("name", PATTERNS)
def test_id_patterns_are_identical(name: str) -> None:
    ts_patterns = dict(_REGEX_CONST_RE.findall(ts_source()))
    assert name in ts_patterns, f"contracts.ts has no 'export const {name} = /.../'"
    py_pattern = getattr(contracts, name)
    assert ts_patterns[name] == py_pattern, (
        f"{name} drifted: contracts.py {py_pattern!r} vs contracts.ts /{ts_patterns[name]}/"
    )


def test_json_schemas_are_up_to_date() -> None:
    problems = load_export_script().check()
    assert problems == [], (
        "docs/schemas/ is out of date; run "
        "'uv run --project backend python scripts/export_schemas.py' from the repo root:\n  "
        + "\n  ".join(problems)
    )


@pytest.mark.parametrize("name", CONSTANTS)
def test_constants_are_identical(name: str) -> None:
    ts_consts = dict(_CONST_RE.findall(ts_source()))
    assert name in ts_consts, f"contracts.ts has no 'export const {name} = ...'"
    raw = ts_consts[name]
    ts_value = re.findall(r'"([^"]*)"', raw)
    py_value = getattr(contracts, name)
    if isinstance(py_value, str):
        assert ts_value == [py_value], f"{name} drifted: {py_value!r} vs {raw}"
    else:
        assert sorted(ts_value) == sorted(py_value), f"{name} drifted: {sorted(py_value)} vs {raw}"
