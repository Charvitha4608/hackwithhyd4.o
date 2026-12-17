"""FakeMemory: an in-process stand-in for Hindsight (tests, ``SAHAY_FAKE_ALL=1``, replay dry-run).

It behaves like the parts of Hindsight Sahay relies on, so the app and the golden test run
offline with the same code path as production:

* ``retain`` stores items per bank and document; re-using a ``document_id`` REPLACES the document
  (Hindsight's default ``update_mode: replace``), so re-runs never duplicate.
* ``recall`` filters by tags with Hindsight's ``tags_match`` semantics (``any``/``all`` include
  untagged memories, ``*_strict`` do not, ``exact`` needs the same tag set) and by ``types``.
  - a **demo bank** (``sahay-<elder>-day<N>``) also answers with synthetic OBSERVATIONS derived from
    its cached scoreboard ``data/state/<bank>.json`` ("Amma often taps the clock icon (Recents)
    next to the star at step find_star (seen 5 times, last on 2026-11-29)", proof_count 5): what
    Hindsight's consolidation would have produced from the replayed sessions;
  - ``sahay-community`` is pre-seeded with ``data/community_seed.md`` (same items setup_banks sends);
  - every other bank answers with what was retained (each line as its own observation,
    proof_count 1: a simplification, a fake does not consolidate).
* Test hooks: ``calls`` (per method), ``retained`` (every item ever stored, so a test can prove a
  PIN never reached memory), ``fail_banks`` / ``fail_all`` (raise ``MemoryUnavailable``),
  ``latency_s`` + ``max_in_flight`` (prove recalls run in parallel).
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from app.config import IST, SIM_HOUR, SimClock, get_settings
from app.contracts import RecalledItem
from app.data import STATE_DIR, load_family
from app.engine.learner import Scoreboard
from app.memory.adapter import Budget, MemoryUnavailable, RetainItem, TagsMatch
from app.memory.banks import COMMUNITY_BANK, is_demo_bank
from app.memory.chips import kc_catalogue, slip_catalogue, slip_label
from app.memory.scoreboard_store import load_scoreboard

_DEMO_BANK = re.compile(r"^sahay-(?P<elder>[a-z][a-z0-9_]*)-day(?P<day>[0-9]+)$")
#: which message a STOP group was about (same words as the engine's STOP event line)
STOP_GROUP_LABEL: dict[str, str] = {
    "authority": "fake-police",
    "secret": "secret-code request",
    "install": "install request",
}
#: p_known at or above this = "does it alone" (the L3 threshold of engine/levels.py)
ALONE_P_KNOWN = 0.9


def tags_match_ok(item_tags: Sequence[str], tags: Sequence[str], mode: TagsMatch) -> bool:
    """Hindsight's tag filter (hindsight.ai/oss recall docs, checked 17 Dec 2026)."""
    have, want = set(item_tags), set(tags)
    if mode == "exact":
        return have == want
    if not want:
        return True
    if mode == "any":
        return not have or bool(have & want)
    if mode == "all":
        return not have or want <= have
    if mode == "any_strict":
        return bool(have) and bool(have & want)
    return bool(have) and want <= have  # all_strict


def elder_display(elder_id: str) -> str:
    try:
        return load_family().elder(elder_id).display_en
    except (KeyError, FileNotFoundError):
        return elder_id.replace("_", " ").title()


def _at_sim_evening(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, SIM_HOUR, 0, tzinfo=IST)


@dataclass(frozen=True)
class _Stored:
    id: str
    bank_id: str
    document_id: str
    item: RetainItem


class FakeMemory:
    """In-process memory. Async methods so it is a drop-in ``MemoryAdapter``."""

    def __init__(
        self,
        *,
        clock: SimClock | None = None,
        state_dir: Path = STATE_DIR,
        seed_community: bool = True,
        latency_s: float = 0.0,
    ) -> None:
        self.clock = clock or get_settings().clock
        self.state_dir = state_dir
        self.latency_s = latency_s
        #: bank -> document_id -> stored items
        self.banks: dict[str, dict[str, list[_Stored]]] = {}
        self.banks_created: set[str] = set()
        #: every (bank_id, document_id, item) ever retained, in order (tests inspect this)
        self.retained: list[tuple[str, str, RetainItem]] = []
        self.calls: Counter[str] = Counter()
        self.fail_banks: set[str] = set()
        self.fail_all = False
        self.in_flight = 0
        self.max_in_flight = 0
        if seed_community:
            from app.memory.gateway import community_seed_items, community_seed_document_id

            for n, item in enumerate(community_seed_items(self.clock.at_day(1)), start=1):
                self._store(COMMUNITY_BANK, community_seed_document_id(n), [item], record=False)

    # -- helpers ---------------------------------------------------------------------------

    @property
    def total_calls(self) -> int:
        return sum(self.calls.values())

    async def _enter(self, method: str, bank_id: str) -> None:
        self.calls[method] += 1
        if self.fail_all or bank_id in self.fail_banks:
            raise MemoryUnavailable(f"fake memory: {method} on {bank_id} failed (test hook)")
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            if self.latency_s:
                await asyncio.sleep(self.latency_s)
        finally:
            self.in_flight -= 1

    def _store(self, bank_id: str, document_id: str, items: Sequence[RetainItem], *, record: bool) -> int:
        bank = self.banks.setdefault(bank_id, {})
        bank[document_id] = [
            _Stored(f"{bank_id}:{document_id}:{i}", bank_id, document_id, it) for i, it in enumerate(items)
        ]
        if record:
            self.retained.extend((bank_id, document_id, it) for it in items)
        return len(items)

    def stored_items(self, bank_id: str) -> list[RetainItem]:
        """Everything currently in a bank (after replaces and deletes)."""
        return [s.item for docs in self.banks.get(bank_id, {}).values() for s in docs]

    def documents(self, bank_id: str) -> list[str]:
        return list(self.banks.get(bank_id, {}))

    def _synthetic(self, bank_id: str) -> list[tuple[RecalledItem, tuple[str, ...]]]:
        """Observations Hindsight would hold for a demo bank, from its cached scoreboard."""
        m = _DEMO_BANK.match(bank_id)
        if not m:
            return []
        elder = m.group("elder")
        sb: Scoreboard = load_scoreboard(bank_id, elder, self.state_dir)
        who = elder_display(elder)
        kcs = kc_catalogue()
        slips = slip_catalogue()
        out: list[tuple[RecalledItem, tuple[str, ...]]] = []
        for key, stat in sorted(sb.slips.items()):
            if not stat.count:
                continue
            kc, _, element = key.partition("|")
            info = slips.get((kc, element))
            step = info.step_id if info else (kcs[kc].step_id if kc in kcs else kc)
            app = info.app if info else (kcs[kc].app if kc in kcs else "phone")
            times = "once" if stat.count == 1 else f"{stat.count} times"
            verb = "has tapped" if stat.count == 1 else "often taps"
            last = stat.last_seen
            text = (
                f"{who} {verb} {slip_label(kc, element)} at step {step} "
                f"(seen {times}, last on {last.isoformat() if last else 'an earlier day'})"
            )
            out.append(
                (
                    RecalledItem(
                        id=f"fake-obs:{bank_id}:slip:{kc}:{element}",
                        text=text,
                        type="observation",
                        bank_id=bank_id,
                        proof_count=stat.count,
                        occurred_at=_at_sim_evening(last) if last else None,
                    ),
                    (f"elder:{elder}", f"app:{app}", f"kc:{kc}", "event:slip", "source:observed"),
                )
            )
        for kc, st in sorted(sb.kcs.items()):
            if st.p_known < ALONE_P_KNOWN:
                continue
            info_kc = kcs.get(kc)
            step = info_kc.step_id if info_kc else kc
            app = info_kc.app if info_kc else "phone"
            out.append(
                (
                    RecalledItem(
                        id=f"fake-obs:{bank_id}:alone:{kc}",
                        text=f"{who} completes step {step} alone",
                        type="observation",
                        bank_id=bank_id,
                        proof_count=max(1, st.unprompted),
                        occurred_at=st.last_seen.astimezone(IST) if st.last_seen and st.last_seen.tzinfo else None,
                    ),
                    (f"elder:{elder}", f"app:{app}", f"kc:{kc}", "event:success", "source:observed"),
                )
            )
        for group, stat in sorted(sb.stops.items()):
            if not stat.count:
                continue
            times = "once" if stat.count == 1 else f"{stat.count} times"
            last = stat.last_seen
            out.append(
                (
                    RecalledItem(
                        id=f"fake-obs:{bank_id}:stop:{group}",
                        text=(
                            f"{who} stopped before paying after a {STOP_GROUP_LABEL.get(group, group)} message "
                            f"(seen {times}, last on {last.isoformat() if last else 'an earlier day'})"
                        ),
                        type="observation",
                        bank_id=bank_id,
                        proof_count=stat.count,
                        occurred_at=_at_sim_evening(last) if last else None,
                    ),
                    (f"elder:{elder}", "app:messages", "event:stop", "source:observed"),
                )
            )
        if sb.max_paid > 0:
            out.append(
                (
                    RecalledItem(
                        id=f"fake-obs:{bank_id}:max_paid",
                        text=f"The largest payment {who} has completed with DemoBank is ₹{sb.max_paid:,}",
                        type="observation",
                        bank_id=bank_id,
                        proof_count=1,
                    ),
                    (f"elder:{elder}", "app:bank", "source:observed"),
                )
            )
        return out

    # -- MemoryAdapter ---------------------------------------------------------------------

    async def recall(
        self,
        bank_id: str,
        query: str,
        *,
        tags: Sequence[str],
        tags_match: TagsMatch,
        query_timestamp: datetime,
        budget: Budget = "low",
        types: Sequence[str] = ("observation",),
    ) -> list[RecalledItem]:
        await self._enter("recall", bank_id)
        found: list[tuple[RecalledItem, tuple[str, ...]]] = []
        if is_demo_bank(bank_id):
            found.extend(self._synthetic(bank_id))
        for docs in self.banks.get(bank_id, {}).values():
            for s in docs:
                found.append(
                    (
                        RecalledItem(
                            id=s.id,
                            text=s.item.content,
                            type="observation",
                            bank_id=bank_id,
                            proof_count=1,
                            occurred_at=s.item.timestamp,
                        ),
                        s.item.tags,
                    )
                )
        wanted = set(types)
        out = [r for r, t in found if r.type in wanted and tags_match_ok(t, tags, tags_match)]
        out.sort(key=lambda r: -(r.proof_count or 0))
        return out

    async def retain(self, bank_id: str, items: Sequence[RetainItem], *, document_id: str) -> int:
        await self._enter("retain", bank_id)
        return self._store(bank_id, document_id, items, record=True)

    async def delete_document(self, bank_id: str, document_id: str) -> bool:
        await self._enter("delete_document", bank_id)
        return self.banks.get(bank_id, {}).pop(document_id, None) is not None

    async def delete_bank_memories(self, bank_id: str) -> bool:
        await self._enter("delete_bank_memories", bank_id)
        self.banks.pop(bank_id, None)
        return True

    async def ensure_bank(self, bank_id: str) -> None:
        await self._enter("ensure_bank", bank_id)
        self.banks_created.add(bank_id)
