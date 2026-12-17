"""scripts/setup_banks.py: the plan is built offline and matches docs/CONTRACTS.md 9; applying it
is idempotent, treats a Memory Defense refusal as a warning and never prints the key.
No network: the Hindsight client is a fake (invariant 6)."""

from __future__ import annotations

import importlib.util
import re
import sys
from types import ModuleType
from typing import Any

import pytest

from app.config import REPO_ROOT, get_settings
from app.contracts import MENTAL_MODEL_ID_PATTERN
from app.memory.banks import all_demo_banks, is_demo_bank

SCRIPT = REPO_ROOT / "scripts" / "setup_banks.py"
KEY = "hsk_test_key_never_printed_123456"


@pytest.fixture(scope="module")
def setup_banks() -> ModuleType:
    spec = importlib.util.spec_from_file_location("setup_banks_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _contract_promises() -> list[str]:
    text = (REPO_ROOT / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if "Directives = Sahay's Promises" in ln)
    found = re.findall(r"\((\d)\) (.*?)(?= · \(\d\)|\. Created)", line)
    assert [n for n, _ in found] == ["1", "2", "3", "4"]
    return [p for _, p in found]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9;, ]", "", s.lower()).strip()


def test_plan_lists_every_bank(setup_banks: ModuleType) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    ids = [b.bank_id for b in plan.banks]
    assert set(all_demo_banks()) <= set(ids)
    assert {"sahay-amma-live", "sahay-nanna-live", "sahay-family-reddy", "sahay-community"} <= set(ids)
    assert len(ids) == len(set(ids))
    kinds = {b.bank_id: b.kind for b in plan.banks}
    assert all(kinds[b] == "demo" for b in all_demo_banks())


def test_directives_are_the_four_contract_promises_untagged(setup_banks: ModuleType) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    assert [_norm(p.content) for p in plan.directives] == [_norm(p) for p in _contract_promises()]
    assert len({p.name for p in plan.directives}) == 4


def test_four_notebook_models_per_elder_bank(setup_banks: ModuleType) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    elder_banks = [b for b in plan.banks if b.elder_id]
    assert len(plan.models) == 4 * len(elder_banks)
    amma12 = [m for m in plan.models if m.bank_id == "sahay-amma-day12"]
    assert [m.model_id for m in amma12] == [
        "how-amma-learns", "amma-usual-slips", "what-amma-does-alone", "amma-people-and-words"
    ]
    assert [m.name for m in amma12][0] == "How Amma learns"
    assert all(re.match(MENTAL_MODEL_ID_PATTERN, m.model_id) for m in plan.models)
    assert all(m.tags == (f"elder:{m.bank_id.split('-')[1]}",) for m in plan.models)
    assert setup_banks.MODEL_TRIGGER == {"refresh_after_consolidation": True, "tags_match": "any"}


def test_seed_documents_are_scrubbed_tagged_and_never_on_demo_banks(setup_banks: ModuleType) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    community = [s for s in plan.seeds if s.bank_id == "sahay-community"]
    family = [s for s in plan.seeds if s.bank_id == "sahay-family-reddy"]
    assert [s.document_id for s in community] == [f"community-seed-{n}" for n in range(1, len(community) + 1)]
    assert len(community) == 7 and len(family) == 6
    star = community[0].items[0]
    assert {"kc:find_star", "source:community", "app:phone"} <= set(star.tags)
    safety = [s.items[0] for s in community if any(t.startswith("safety:") for t in s.items[0].tags)]
    assert safety and all("app:messages" in it.tags for it in safety)
    assert not any(is_demo_bank(s.bank_id) for s in plan.seeds)
    for s in family:
        it = s.items[0]
        assert not re.search(r"\d{4,}", it.content)  # no phone or payee numbers
        assert "source:family" in it.tags and any(t.startswith("elder:") for t in it.tags)
    assert len({s.document_id for s in plan.seeds}) == len(plan.seeds)  # fixed, unique ids


def test_dry_run_needs_no_network(setup_banks: ModuleType, monkeypatch: pytest.MonkeyPatch,
                                  capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setitem(sys.modules, "hindsight_client", None)  # any import would fail
    monkeypatch.setattr(setup_banks, "_load_env", lambda: None)
    monkeypatch.setenv("HINDSIGHT_API_KEY", KEY)
    assert setup_banks.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "RESULT: DRY RUN OK" in out and "sahay-community" in out and KEY not in out


def test_no_key_skips_cleanly(setup_banks: ModuleType, monkeypatch: pytest.MonkeyPatch,
                              capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(setup_banks, "_load_env", lambda: None)
    monkeypatch.delenv("HINDSIGHT_API_KEY", raising=False)
    assert setup_banks.main([]) == 0
    assert "SKIPPED" in capsys.readouterr().out


class _Refused(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status} for key {KEY}")
        self.status = status


class _FakeHindsight:
    """Records every admin call; Memory Defense is refused like on Hindsight Cloud (400)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.directives: dict[str, list[dict[str, Any]]] = {}
        self.models: dict[tuple[str, str], dict[str, Any]] = {}
        self.docs: dict[tuple[str, str], list[dict[str, Any]]] = {}

    async def acreate_bank(self, bank_id: str, **kw: Any) -> dict:
        self.calls.append(("acreate_bank", (bank_id,), kw))
        return {}

    async def aupdate_bank_config(self, bank_id: str, **kw: Any) -> dict:
        self.calls.append(("aupdate_bank_config", (bank_id,), kw))
        raise _Refused(400)

    async def alist_directives(self, bank_id: str) -> dict:
        return {"items": list(self.directives.get(bank_id, []))}

    async def acreate_directive(self, bank_id: str, *, name: str, content: str, **kw: Any) -> dict:
        self.calls.append(("acreate_directive", (bank_id,), {"name": name, "content": content, **kw}))
        self.directives.setdefault(bank_id, []).append({"name": name, "content": content, "tags": kw.get("tags")})
        return {}

    async def aget_mental_model(self, bank_id: str, model_id: str, detail: str | None = None) -> dict:
        if (bank_id, model_id) not in self.models:
            raise _Refused(404)
        return self.models[(bank_id, model_id)]

    async def acreate_mental_model(self, bank_id: str, **kw: Any) -> dict:
        self.calls.append(("acreate_mental_model", (bank_id,), kw))
        self.models[(bank_id, kw["id"])] = kw
        return {"operation_id": "op-1"}

    async def aretain_batch(self, **kw: Any) -> dict:
        self.calls.append(("aretain_batch", (), kw))
        self.docs[(kw["bank_id"], kw["document_id"])] = kw["items"]
        return {"success": True, "items_count": len(kw["items"])}

    def count(self, name: str) -> int:
        return sum(1 for c in self.calls if c[0] == name)


async def test_run_setup_is_idempotent_and_memory_defense_is_a_warning(
    setup_banks: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    client = _FakeHindsight()
    report = setup_banks.Report(secret=KEY)
    await setup_banks.run_setup(plan, client, report)
    out = capsys.readouterr().out
    assert report.counts["FAIL"] == 0 and report.counts["WARN"] == len(plan.banks)
    assert report.result() == "RESULT: PASS WITH WARNINGS"
    assert "Enterprise-only" in out and KEY not in out

    assert client.count("acreate_bank") == len(plan.banks)
    first_bank = client.calls[0][2]
    assert first_bank["enable_observations"] is True and first_bank["reflect_mission"] and first_bank["retain_mission"]
    md = next(c for c in client.calls if c[0] == "aupdate_bank_config")[2]["memory_defense"]
    assert md == {"enabled": True, "rules": [{"on": "sensitive_data", "action": "redact"}]}
    assert client.count("acreate_directive") == 4 * len(plan.banks)
    assert all(c[2].get("tags") is None for c in client.calls if c[0] == "acreate_directive")  # untagged
    assert client.count("acreate_mental_model") == len(plan.models)
    model_kw = next(c for c in client.calls if c[0] == "acreate_mental_model")[2]
    assert model_kw["trigger"]["refresh_after_consolidation"] is True and "_" not in model_kw["id"]
    assert ("sahay-community", "community-seed-1") in client.docs
    assert client.docs[("sahay-community", "community-seed-1")][0]["tags"]

    # second run: nothing new is created (directives listed first, models checked first)
    await setup_banks.run_setup(plan, client, setup_banks.Report(secret=KEY))
    assert client.count("acreate_directive") == 4 * len(plan.banks)
    assert client.count("acreate_mental_model") == len(plan.models)
    # seeds re-sent with the SAME document ids (Hindsight replaces, so nothing duplicates)
    assert len(client.docs) == len(plan.seeds)


async def test_bank_failure_is_a_fail_and_skips_that_bank(setup_banks: ModuleType) -> None:
    plan = setup_banks.build_plan(get_settings().clock)
    client = _FakeHindsight()

    async def broken(bank_id: str, **kw: Any) -> dict:
        raise _Refused(500)

    client.acreate_bank = broken  # type: ignore[method-assign]
    report = setup_banks.Report(secret=KEY)
    await setup_banks.run_setup(plan, client, report)
    assert report.counts["FAIL"] == len(plan.banks) and report.result().startswith("RESULT: FAIL")
    assert client.count("acreate_mental_model") == 0 and client.docs == {}
