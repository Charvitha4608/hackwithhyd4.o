"""The intent fallback ladder (AGENTS.md section 7.5, docs/CONTRACTS.md section 8).

Groq models in ``settings.groq_models`` order -> deterministic keyword/alias rung -> picture
tiles (``unknown``). Why each piece:

* **retry-after windows**: Groq limits are per model, per organisation (free tier ~10 RPM /
  100 RPD). After a 429 the model is skipped until its window closes, so one busy model costs
  one request, not one per utterance. No retry-after -> a 60 s default window.
* **no key / fake mode**: with ``FakeLLM`` (``SAHAY_FAKE_ALL=1``) the fake is the only model rung
  ("intent:fake"); with a real client but no key the models are skipped silently and the keyword
  rung answers, so the offline demo never waits on a network timeout.
* **cache** by ``sha256(elder, normalised transcript)``: Director replays and repeated phrases do
  not spend quota. Only model answers are cached (a keyword answer given during an outage
  should not outlive the outage).
* **stop_switch** becomes ``unknown`` while ``FEATURE_STOP_SWITCH`` is off (after the cache, so
  flipping the flag takes effect at once).
* every outcome is normalised: ``amount`` only for send_money, ``contact_id`` only for tasks that
  need a person, so a stray field can never pre-fill a money screen.
* ``path_used`` lists every rung tried, for the judge status bar; ``HEALTH`` gets the rung too.
"""

from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from app.config import Settings
from app.contracts import Intent, LlmIntent
from app.data import Family, load_family
from app.health import HEALTH
from app.llm.intent import GroqError, GroqIntentClient, GroqRateLimited, IntentClassifier
from app.llm.keywords import NEEDS_CONTACT, keyword_intent, match_contact, normalise

#: when a 429 carries no retry-after, assume a per-minute limit
DEFAULT_RATE_LIMIT_WINDOW_S = 60.0
CACHE_SIZE = 256
FAKE_MODEL = "fake"


@dataclass(frozen=True)
class IntentOutcome:
    """What the ladder understood. ``path_used`` e.g. ["intent:openai/gpt-oss-120b:429",
    "intent:openai/gpt-oss-20b"]; the route prepends the speech rungs."""

    intent: Intent
    contact_id: str | None
    amount: int | None
    confidence: float
    path_used: list[str] = field(default_factory=list)

    @property
    def needs_tiles(self) -> bool:
        return self.intent == "unknown" or (self.intent in NEEDS_CONTACT and self.contact_id is None)


def _normalised(intent: Intent, contact_id: str | None, amount: int | None) -> tuple[Intent, str | None, int | None]:
    """Each intent carries only its own fields (defence in depth against a confused model)."""
    if intent == "send_money":
        return intent, contact_id, amount
    if intent == "video_call":
        return intent, contact_id, None
    return intent, None, None


class IntentLadder:
    """``await ladder.understand(transcript, elder_id) -> IntentOutcome``. Never raises for a
    service failure: the worst case is ``unknown`` (picture tiles)."""

    def __init__(
        self,
        llm: IntentClassifier,
        settings: Settings,
        family: Family | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        cache_size: int = CACHE_SIZE,
    ) -> None:
        self._llm = llm
        self._settings = settings
        self._family = family if family is not None else load_family()
        self._clock = clock
        #: key -> (outcome, model that answered)
        self._cache: OrderedDict[str, tuple[IntentOutcome, str]] = OrderedDict()
        self._cache_size = cache_size
        #: model -> monotonic time until which it is skipped (after a 429)
        self._blocked_until: dict[str, float] = {}

    @classmethod
    def from_settings(
        cls, settings: Settings, family: Family | None = None, http: httpx.AsyncClient | None = None
    ) -> IntentLadder:
        """Runtime factory: FakeLLM when SAHAY_FAKE_ALL=1, else the real Groq client."""
        if settings.fake_all:
            from app.llm.fake import FakeLLM

            return cls(FakeLLM(), settings, family)
        return cls(GroqIntentClient(settings, http), settings, family)

    @property
    def llm(self) -> IntentClassifier:
        return self._llm

    def clear_cache(self) -> None:
        self._cache.clear()

    def blocked_models(self) -> dict[str, float]:
        """Seconds left per model still inside its retry-after window (for /health detail)."""
        now = self._clock()
        return {m: round(t - now, 1) for m, t in self._blocked_until.items() if t > now}

    @staticmethod
    def cache_key(transcript: str, elder_id: str) -> str:
        return hashlib.sha256(f"{elder_id}\x00{normalise(transcript)}".encode()).hexdigest()

    async def understand(self, transcript: str | None, elder_id: str) -> IntentOutcome:
        if transcript is None or not normalise(transcript):
            return IntentOutcome("unknown", None, None, 0.0, ["intent:tiles"])
        key = self.cache_key(transcript, elder_id)
        hit = self._cache.get(key)
        if hit is not None:
            self._cache.move_to_end(key)
            cached, model = hit
            outcome = IntentOutcome(
                cached.intent, cached.contact_id, cached.amount, cached.confidence, [f"intent:cache:{model}"]
            )
            return self._apply_flags(outcome)
        outcome, answered_by = await self._climb(transcript)
        if answered_by is not None:
            self._cache[key] = (outcome, answered_by)
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return self._apply_flags(outcome)

    # -- internals ------------------------------------------------------------

    def _apply_flags(self, outcome: IntentOutcome) -> IntentOutcome:
        if outcome.intent == "stop_switch" and not self._settings.feature_stop_switch:
            return IntentOutcome("unknown", None, None, 0.0, outcome.path_used)
        return outcome

    def _models(self) -> list[str]:
        if getattr(self._llm, "is_fake", False):
            return [FAKE_MODEL]
        if self._settings.fake_all or not self._llm.ready:
            return []
        return list(self._settings.groq_models)

    async def _climb(self, transcript: str) -> tuple[IntentOutcome, str | None]:
        """(outcome, the model that answered or None for the keyword/tiles rung)."""
        contacts = self._family.contacts
        path: list[str] = []
        models = self._models()
        rate_limited = False
        errors = 0
        for index, model in enumerate(models):
            now = self._clock()
            if self._blocked_until.get(model, 0.0) > now:
                path.append(f"intent:{model}:wait")
                rate_limited = True
                continue
            try:
                answer = await self._llm.classify(model, transcript, contacts)
            except GroqRateLimited as exc:
                window = exc.retry_after if exc.retry_after is not None else DEFAULT_RATE_LIMIT_WINDOW_S
                self._blocked_until[model] = now + window
                path.append(f"intent:{model}:429")
                rate_limited = True
                continue
            except GroqError as exc:
                path.append(f"intent:{model}:{exc.code}")
                errors += 1
                continue
            path.append(f"intent:{model}")
            self._report_model(model, index)
            return self._from_answer(answer, transcript, path), model

        # keyword / alias rung
        match = keyword_intent(transcript, contacts)
        if match.intent != "unknown":
            path.append("intent:keyword")
            rung = "keyword"
        else:
            path.append("intent:tiles")
            rung = "tiles"
        if any(m != FAKE_MODEL for m in models):
            state = "fallback" if rate_limited else "down"
            HEALTH.report("groq", state, rung=rung, detail=f"{errors} error(s), rate limited: {rate_limited}")
        intent, contact, amount = _normalised(match.intent, match.contact_id, match.amount)
        return IntentOutcome(intent, contact, amount, match.confidence, path), None

    def _from_answer(self, answer: LlmIntent, transcript: str, path: list[str]) -> IntentOutcome:
        contact = answer.contact_id
        if answer.intent in NEEDS_CONTACT and contact is None:
            # The model got the task but missed the person (e.g. a nickname it does not know):
            # the deterministic alias table may still know her word for them.
            contact = match_contact(transcript, self._family.contacts)
            if contact is not None:
                path.append("intent:alias")
        intent, contact, amount = _normalised(answer.intent, contact, answer.amount)
        return IntentOutcome(intent, contact, amount, answer.confidence, path)

    def _report_model(self, model: str, index: int) -> None:
        if model == FAKE_MODEL:
            return  # /health shows "fake" for every service in fake mode anyway
        latency = getattr(self._llm, "last_latency_ms", None)
        HEALTH.report("groq", "ok" if index == 0 else "fallback", rung=model, latency_ms=latency)

