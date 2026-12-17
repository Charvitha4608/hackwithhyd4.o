"""FakeLLM: the offline stand-in for Groq (tests, replay simulator, SAHAY_FAKE_ALL=1).

Same interface as ``GroqIntentClient`` so the ladder cannot tell them apart. It is deterministic
(keyword rules from ``llm/keywords.py``) and it records every call in ``calls``: the scam tests
assert that list stays EMPTY, proving attacker text never reaches "the LLM" (invariant 3).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.contracts import LlmIntent
from app.data import Contact
from app.llm.intent import GroqRateLimited, GroqUnavailable, clean_transcript
from app.llm.keywords import keyword_intent


@dataclass(frozen=True)
class FakeCall:
    model: str
    transcript: str


@dataclass
class FakeLLM:
    """Keyword-rule classifier. ``fail_with`` makes every call raise (to test the ladder)."""

    is_fake: bool = True
    calls: list[FakeCall] = field(default_factory=list)
    fail_with: GroqRateLimited | GroqUnavailable | None = None

    @property
    def ready(self) -> bool:
        return True

    async def classify(self, model: str, transcript: str, contacts: Sequence[Contact]) -> LlmIntent:
        self.calls.append(FakeCall(model=model, transcript=clean_transcript(transcript)))
        if self.fail_with is not None:
            raise self.fail_with
        m = keyword_intent(transcript, contacts)
        return LlmIntent(intent=m.intent, contact_id=m.contact_id, amount=m.amount, confidence=m.confidence)

    async def aclose(self) -> None:
        """Nothing to close; present so the runtime can treat every classifier alike."""
