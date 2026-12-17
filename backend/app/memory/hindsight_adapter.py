"""HindsightAdapter: the real memory, on ``hindsight_client.Hindsight`` (hindsight-client 1.3.2).

Method names and arguments were checked against the installed package source
(``.venv/Lib/site-packages/hindsight_client/hindsight_client.py``) and scripts/spike_hindsight.py
(verified against Hindsight Cloud on 16 Dec 2026):

* ``arecall(bank_id=, query=, types=, budget=, tags=, tags_match=, query_timestamp=iso)`` -> ``.results``
  (``RecallResult``: id, text, type, occurred_start, occurred_end, mentioned_at, proof_count, tags).
  Dates (hindsight.ai/oss/developer/api/recall, read 17 Dec): ``occurred_start``/``occurred_end`` =
  when the described event happened, extracted by the LLM during retain (our retain ``timestamp``
  is injected into that prompt as the event date) and ``null`` when the content has no temporal
  information; ``mentioned_at`` = when the fact was retained into the bank. Only the first two
  are event dates, so only they feed ``RecalledItem.occurred_at``.
* ``aretain_batch(bank_id=, items=[...], document_id=, retain_async=False)``
* ``documents.delete_document(bank_id=, document_id=)`` (404 = no such document)
* ``memory.clear_bank_memories(bank_id)``; ``acreate_bank(bank_id, reflect_mission=, retain_mission=,
  enable_observations=True)`` (create-or-update).

Every call has its own timeout; any failure becomes ``MemoryUnavailable`` (the gateway falls back
to the cached scoreboard, ``source: cache``). Successful calls report their latency to HEALTH.
Error texts never include the API key (the client never puts it in messages; we also strip it).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Sequence
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.contracts import RecalledItem
from app.health import HEALTH
from app.memory.adapter import (
    REFLECT_MISSION,
    RETAIN_MISSION,
    Budget,
    MemoryUnavailable,
    RetainItem,
    TagsMatch,
)


DEFAULT_TIMEOUT_S = 10.0
_RECALLED_TYPES = {"observation", "world", "experience", "mental_model", "directive"}


def _field(obj: Any, name: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _status(exc: BaseException) -> int | None:
    status = getattr(exc, "status", None)
    return status if isinstance(status, int) else None


def event_date(result: Any) -> datetime | None:
    """The documented EVENT date of a recall result: ``occurred_start``, else ``occurred_end``.

    ``mentioned_at`` is deliberately not used: the docs define it as the time the fact was
    retained, which is not the simulated day the event happened on. A result with neither is
    undated (``None``); the gateway keeps undated live-bank results instead of dropping them."""
    for name in ("occurred_start", "occurred_end"):
        at = _parse_dt(_field(result, name))
        if at is not None:
            return at if at.tzinfo is not None else at.replace(tzinfo=UTC)  # naive ISO = UTC
    return None


def to_recalled(result: Any, bank_id: str) -> RecalledItem:
    """A Hindsight RecallResult -> our RecalledItem (``occurred_at`` = ``event_date``)."""
    rtype = _field(result, "type") or "observation"
    proof = _field(result, "proof_count")
    return RecalledItem(
        id=str(_field(result, "id")),
        text=str(_field(result, "text") or ""),
        type=rtype if rtype in _RECALLED_TYPES else "observation",
        bank_id=bank_id,
        proof_count=proof if isinstance(proof, int) else None,
        occurred_at=event_date(result),
    )


class HindsightAdapter:
    """``MemoryAdapter`` on Hindsight Cloud. Pass ``client`` in tests (any object with the same
    async methods); otherwise the real client is built lazily from settings."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        client: Any | None = None,
    ) -> None:
        self._base_url = base_url
        self._api_key = api_key
        self._timeout_s = timeout_s
        self._client = client

    @classmethod
    def from_settings(cls, settings: Settings, *, timeout_s: float = DEFAULT_TIMEOUT_S) -> HindsightAdapter:
        return cls(base_url=settings.hindsight_base_url, api_key=settings.hindsight_api_key, timeout_s=timeout_s)

    @property
    def configured(self) -> bool:
        """Can this adapter ever answer? False without a key (and no injected client): the
        gateway then makes no call at all and reports source "cache"."""
        return self._client is not None or bool(self._api_key)

    def __repr__(self) -> str:  # never show the key
        return f"HindsightAdapter(base_url={self._base_url!r})"

    @property
    def client(self) -> Any:
        """The underlying ``hindsight_client.Hindsight`` (setup_banks uses it for bank admin)."""
        if self._client is None:
            if not self._api_key:
                raise MemoryUnavailable("HINDSIGHT_API_KEY is not set")
            from hindsight_client import Hindsight

            self._client = Hindsight(base_url=self._base_url, api_key=self._api_key, timeout=self._timeout_s)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:  # noqa: BLE001 - closing must never fail the caller
                pass

    def _clean(self, text: str) -> str:
        if self._api_key:
            text = text.replace(self._api_key, "[key hidden]")
        return text[:300]

    async def _call(self, what: str, make: Any) -> Any:
        """Run one client call with a timeout; map every failure to MemoryUnavailable."""
        t0 = time.perf_counter()
        try:
            awaitable: Awaitable[Any] = make()
            result = await asyncio.wait_for(awaitable, timeout=self._timeout_s)
        except MemoryUnavailable:
            raise
        except TimeoutError as exc:
            raise MemoryUnavailable(f"hindsight {what}: timed out after {self._timeout_s:.1f} s") from exc
        except Exception as exc:  # noqa: BLE001 - every client error becomes "memory offline"
            status = _status(exc)
            detail = f"HTTP {status}" if status else type(exc).__name__
            err = MemoryUnavailable(self._clean(f"hindsight {what}: {detail}: {exc}"))
            err.status = status  # type: ignore[attr-defined]
            raise err from exc
        latency = int((time.perf_counter() - t0) * 1000)
        HEALTH.report("hindsight", "ok", rung="hindsight", latency_ms=latency)
        return result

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
        response = await self._call(
            "recall",
            lambda: self.client.arecall(
                bank_id=bank_id,
                query=query,
                types=list(types),
                budget=budget,
                tags=list(tags) or None,
                tags_match=tags_match,
                query_timestamp=query_timestamp.isoformat(),
            ),
        )
        return [to_recalled(r, bank_id) for r in (_field(response, "results") or [])]

    async def retain(self, bank_id: str, items: Sequence[RetainItem], *, document_id: str) -> int:
        if not items:
            return 0
        response = await self._call(
            "retain",
            lambda: self.client.aretain_batch(
                bank_id=bank_id,
                items=[it.to_hindsight() for it in items],
                document_id=document_id,
                retain_async=False,
            ),
        )
        if _field(response, "success") is False:
            raise MemoryUnavailable(f"hindsight retain: not confirmed for {bank_id}")
        count = _field(response, "items_count")
        return count if isinstance(count, int) else len(items)

    async def delete_document(self, bank_id: str, document_id: str) -> bool:
        try:
            await self._call(
                "delete_document",
                lambda: self.client.documents.delete_document(
                    bank_id=bank_id, document_id=document_id, _request_timeout=self._timeout_s
                ),
            )
        except MemoryUnavailable as exc:
            if getattr(exc, "status", None) == 404:
                return False
            raise
        return True

    async def delete_bank_memories(self, bank_id: str) -> bool:
        try:
            await self._call(
                "clear_bank_memories",
                lambda: self.client.memory.clear_bank_memories(bank_id, _request_timeout=self._timeout_s),
            )
        except MemoryUnavailable as exc:
            if getattr(exc, "status", None) == 404:
                return False  # no such bank: nothing to forget
            raise
        return True

    async def ensure_bank(self, bank_id: str) -> None:
        await self._call(
            "create_bank",
            lambda: self.client.acreate_bank(
                bank_id,
                reflect_mission=REFLECT_MISSION,
                retain_mission=RETAIN_MISSION,
                enable_observations=True,
            ),
        )
