"""Create (or update) Sahay's Hindsight memory banks. Safe to run again: everything is idempotent.

What it does, in plain English
  1. creates or updates every bank in docs/CONTRACTS.md section 9: the demo banks (read-only at
     runtime, filled later by replay_simulator.py --build-banks), one live (scratch) bank per
     elder, the family bank and the community bank, each with its reflect + retain mission
  2. asks for Hindsight Memory Defense on each bank. On Hindsight Cloud this is Enterprise-only,
     so a refusal is a WARN, not a FAIL: privacy.scrub() in our code is the real control
  3. adds Sahay's 4 Promises as UNTAGGED directives (listed first, so nothing is duplicated)
  4. creates the 4 Notebook mental models on every elder bank (ids with hyphens, loose tags,
     refreshed after each consolidation)
  5. seeds the community bank from data/community_seed.md and the family bank with people,
     nicknames and trusted persons (scrubbed; never a phone or payee number). Fixed document ids,
     so a re-run replaces instead of duplicating

Run from the repo root after filling in .env (needs HINDSIGHT_API_KEY):
  uv run --project backend python scripts/setup_banks.py --dry-run     (prints the plan, no network)
  uv run --project backend python scripts/setup_banks.py
Prints PASS / WARN / FAIL / INFO lines and ends with "RESULT: PASS", "RESULT: PASS WITH WARNINGS"
or "RESULT: FAIL (n failed)" (exit code 1). The API key is never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import SimClock, get_settings  # noqa: E402
from app.data import load_family  # noqa: E402
from app.memory.adapter import (  # noqa: E402
    MEMORY_DEFENSE_POLICY,
    PROMISES,
    REFLECT_MISSION,
    RETAIN_MISSION,
    Promise,
    RetainItem,
)
from app.memory.banks import (  # noqa: E402
    COMMUNITY_BANK,
    all_demo_banks,
    assert_writable,
    family_bank_id,
    is_demo_bank,
    live_bank_id,
)
from app.memory.gateway import (  # noqa: E402
    community_seed_document_id,
    community_seed_items,
    family_seed_items,
)
from app.memory.notebook import model_specs  # noqa: E402

PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"
#: Memory Defense refusals that mean "not on your plan", not "broken"
SOFT_STATUSES = {400, 402, 403, 404, 405, 422, 501}
MODEL_TRIGGER: dict[str, Any] = {"refresh_after_consolidation": True, "tags_match": "any"}


# ---------------------------------------------------------------------------
# The plan (pure: built without any network call)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BankPlan:
    bank_id: str
    kind: str  # demo | live | family | community
    #: the elder whose Notebook lives in this bank (demo + live banks)
    elder_id: str | None = None


@dataclass(frozen=True)
class ModelPlan:
    bank_id: str
    model_id: str
    name: str
    source_query: str
    tags: tuple[str, ...]


@dataclass(frozen=True)
class SeedDoc:
    bank_id: str
    document_id: str
    items: tuple[RetainItem, ...]


@dataclass
class Plan:
    banks: list[BankPlan] = field(default_factory=list)
    directives: tuple[Promise, ...] = PROMISES
    models: list[ModelPlan] = field(default_factory=list)
    seeds: list[SeedDoc] = field(default_factory=list)


def _elder_of_demo(bank_id: str) -> str:
    # sahay-<elder>-day<N>
    return bank_id[len("sahay-") : bank_id.rindex("-day")]


def model_queries(who: str) -> dict[str, str]:
    """The source query of each Notebook page, keyed by the page's position (0-3)."""
    return {
        "learns": (
            f"How does {who} learn to use the phone: which steps need full guidance, which need only "
            f"a short hint, and which can {who} do alone? What helps {who} most?"
        ),
        "slips": f"What are {who}'s usual slips when using the phone, at which step, and how often do they happen?",
        "alone": f"What can {who} now do alone on the phone, without any help from Sahay?",
        "people": (
            f"Who are {who}'s people, which nicknames and words does {who} use for them, "
            f"and what are {who}'s routines?"
        ),
    }


def build_plan(clock: SimClock | None = None) -> Plan:
    """Everything setup would do, as data. No network, no key needed."""
    clock = clock or get_settings().clock
    fam = load_family()
    plan = Plan()
    for bank in all_demo_banks():
        plan.banks.append(BankPlan(bank, "demo", _elder_of_demo(bank)))
    for elder in fam.elders:
        plan.banks.append(BankPlan(live_bank_id(elder.elder_id), "live", elder.elder_id))
    plan.banks.append(BankPlan(family_bank_id(fam.family_id), "family"))
    plan.banks.append(BankPlan(COMMUNITY_BANK, "community"))

    displays = {e.elder_id: e.display_en for e in fam.elders}
    for b in plan.banks:
        if not b.elder_id:
            continue
        who = displays.get(b.elder_id, b.elder_id.title())
        queries = list(model_queries(who).values())
        for (model_id, title), query in zip(model_specs(b.elder_id, who), queries, strict=True):
            plan.models.append(ModelPlan(b.bank_id, model_id, title, query, (f"elder:{b.elder_id}",)))

    start = clock.at_day(1)
    for n, item in enumerate(community_seed_items(start), start=1):
        plan.seeds.append(SeedDoc(COMMUNITY_BANK, community_seed_document_id(n), (item,)))
    for doc_id, item in family_seed_items(start):
        plan.seeds.append(SeedDoc(family_bank_id(fam.family_id), doc_id, (item,)))
    return plan


def describe_plan(plan: Plan) -> list[str]:
    lines = [f"Banks ({len(plan.banks)}):"]
    for b in plan.banks:
        note = " (read-only at runtime)" if b.kind == "demo" else ""
        lines.append(f"  - {b.bank_id} [{b.kind}]{note}")
    lines.append(f"Directives on every bank (untagged): {', '.join(p.name for p in plan.directives)}")
    lines.append(f"Mental models ({len(plan.models)}):")
    for m in plan.models:
        lines.append(f"  - {m.bank_id} / {m.model_id} \"{m.name}\" tags={list(m.tags)}")
    lines.append(f"Seed documents ({len(plan.seeds)}):")
    for s in plan.seeds:
        lines.append(f"  - {s.bank_id} / {s.document_id}: {s.items[0].content[:90]}")
    return lines


# ---------------------------------------------------------------------------
# Running it against Hindsight
# ---------------------------------------------------------------------------


class Report:
    def __init__(self, secret: str | None = None) -> None:
        self.secret = secret
        self.counts = {PASS: 0, WARN: 0, FAIL: 0, INFO: 0}

    def clean(self, text: Any) -> str:
        s = str(text)
        if self.secret:
            s = s.replace(self.secret, "[key hidden]")
        return s[:300]

    def line(self, tag: str, text: str) -> None:
        self.counts[tag] += 1
        print(f"{tag}: {self.clean(text)}")

    def result(self) -> str:
        if self.counts[FAIL]:
            return f"RESULT: FAIL ({self.counts[FAIL]} failed)"
        return "RESULT: PASS WITH WARNINGS" if self.counts[WARN] else "RESULT: PASS"


def _status(exc: BaseException) -> int | None:
    s = getattr(exc, "status", None)
    return s if isinstance(s, int) else None


def _field(obj: Any, name: str) -> Any:
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


async def _attempt(awaitable: Any, timeout_s: float) -> tuple[Any, BaseException | None]:
    try:
        return await asyncio.wait_for(awaitable, timeout=timeout_s), None
    except Exception as exc:  # noqa: BLE001 - reported as a line, key removed
        return None, exc


def _why(exc: BaseException) -> str:
    st = _status(exc)
    return f"HTTP {st}" if st else f"{type(exc).__name__}: {exc}"


async def run_setup(plan: Plan, client: Any, report: Report, *, timeout_s: float = 30.0) -> None:
    """Apply the plan with a ``hindsight_client.Hindsight``-like client (tests pass a fake)."""
    ok_banks: set[str] = set()
    for b in plan.banks:
        _, err = await _attempt(
            client.acreate_bank(
                b.bank_id, reflect_mission=REFLECT_MISSION, retain_mission=RETAIN_MISSION, enable_observations=True
            ),
            timeout_s,
        )
        if err:
            report.line(FAIL, f"bank {b.bank_id}: could not create/update: {_why(err)}")
            continue
        ok_banks.add(b.bank_id)
        report.line(PASS, f"bank {b.bank_id} [{b.kind}] created or updated with its missions")

        _, err = await _attempt(client.aupdate_bank_config(b.bank_id, memory_defense=MEMORY_DEFENSE_POLICY), timeout_s)
        if err is None:
            report.line(PASS, f"bank {b.bank_id}: Memory Defense accepted (a bonus layer; scrub() still runs)")
        elif _status(err) in SOFT_STATUSES or _status(err) is None:
            report.line(
                WARN,
                f"bank {b.bank_id}: Memory Defense refused ({_why(err)}). Enterprise-only on Hindsight Cloud; "
                "privacy.scrub() is the real control",
            )
        else:
            report.line(WARN, f"bank {b.bank_id}: Memory Defense request failed ({_why(err)})")

        listed, err = await _attempt(client.alist_directives(b.bank_id), timeout_s)
        if err:
            report.line(FAIL, f"bank {b.bank_id}: could not list directives: {_why(err)}")
        else:
            existing = {_field(d, "name") for d in (_field(listed, "items") or [])}
            for p in plan.directives:
                if p.name in existing:
                    report.line(INFO, f"bank {b.bank_id}: directive {p.name} already there")
                    continue
                _, err = await _attempt(client.acreate_directive(b.bank_id, name=p.name, content=p.content), timeout_s)
                if err:
                    report.line(FAIL, f"bank {b.bank_id}: directive {p.name} not created: {_why(err)}")
                else:
                    report.line(PASS, f"bank {b.bank_id}: directive {p.name} created (untagged)")

    for m in plan.models:
        if m.bank_id not in ok_banks:
            continue
        got, err = await _attempt(client.aget_mental_model(m.bank_id, m.model_id, detail="metadata"), timeout_s)
        if err is None and got is not None:
            report.line(INFO, f"model {m.bank_id}/{m.model_id} already exists")
            continue
        if err is not None and _status(err) != 404:
            report.line(FAIL, f"model {m.bank_id}/{m.model_id}: could not check: {_why(err)}")
            continue
        _, err = await _attempt(
            client.acreate_mental_model(
                m.bank_id,
                name=m.name,
                source_query=m.source_query,
                tags=list(m.tags),
                trigger=dict(MODEL_TRIGGER),
                id=m.model_id,
            ),
            timeout_s,
        )
        if err:
            report.line(FAIL, f"model {m.bank_id}/{m.model_id} not created: {_why(err)}")
        else:
            report.line(PASS, f"model {m.bank_id}/{m.model_id} \"{m.name}\" created")

    for s in plan.seeds:
        if s.bank_id not in ok_banks:
            continue
        assert_writable(s.bank_id, allow_demo_bank_writes=False)  # seeds never go to a demo bank
        resp, err = await _attempt(
            client.aretain_batch(
                bank_id=s.bank_id,
                items=[it.to_hindsight() for it in s.items],
                document_id=s.document_id,
                retain_async=False,
            ),
            timeout_s,
        )
        if err or _field(resp, "success") is False:
            report.line(FAIL, f"seed {s.bank_id}/{s.document_id} not stored: {_why(err) if err else 'not confirmed'}")
        else:
            report.line(PASS, f"seed {s.bank_id}/{s.document_id} stored (replaces any earlier copy)")


def _load_env() -> None:
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("WARN: python-dotenv is missing, so .env was not read. Run with: uv run --project backend ...")
        return
    load_dotenv(env_file, override=False)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Create Sahay's Hindsight banks, Promises, Notebook models and seeds.")
    p.add_argument("--dry-run", action="store_true", help="print the plan only (no network, no key needed)")
    p.add_argument("--timeout", type=float, default=30.0, help="seconds per Hindsight call (default 30)")
    return p


async def amain(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    _load_env()
    get_settings.cache_clear()
    settings = get_settings()
    plan = build_plan(settings.clock)
    assert not any(is_demo_bank(s.bank_id) for s in plan.seeds)

    if args.dry_run:
        print("DRY RUN: nothing is sent to Hindsight.")
        for line in describe_plan(plan):
            print(line)
        print("RESULT: DRY RUN OK")
        return 0

    api_key = (os.environ.get("HINDSIGHT_API_KEY") or "").strip()
    if not api_key:
        print("SKIPPED: set HINDSIGHT_API_KEY in .env (copy .env.example to .env first), or use --dry-run")
        return 0
    report = Report(secret=api_key)
    print(f"Hindsight: {settings.hindsight_base_url} (key hidden)")
    try:
        from hindsight_client import Hindsight
    except ImportError:
        report.line(FAIL, "the hindsight-client package is missing. Run: uv sync --project backend")
        print(report.result())
        return 1
    client = Hindsight(base_url=settings.hindsight_base_url, api_key=api_key, timeout=float(args.timeout))
    try:
        await run_setup(plan, client, report, timeout_s=float(args.timeout))
    finally:
        try:
            await client.aclose()
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(0.25)  # let aiohttp close its SSL connections cleanly (Windows)
    print(report.result())
    return 1 if report.counts[FAIL] else 0


def main(argv: Sequence[str] | None = None) -> int:
    return asyncio.run(amain(argv))


if __name__ == "__main__":
    sys.exit(main())
