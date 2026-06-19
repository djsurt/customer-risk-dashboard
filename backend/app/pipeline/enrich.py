"""Per-event enrichment: classify a raw message into structured signal fields.

LLM path uses Claude Haiku (cheap/fast) with structured outputs. The deterministic
fallback uses keyword heuristics and a canonical-topic map so that, even without
an API key, near-duplicate phrasings ("login is broken" / "still can't log in")
map to the same canonical topic and therefore cluster together downstream.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from app import config
from app.llm import structured

Category = Literal[
    "complaint", "question", "praise", "billing", "usage", "onboarding", "casual", "other"
]

# Fixed grouping taxonomy. canonical_topic is the cluster key used by the
# de-duplication step, so it MUST come from a closed set — free-text topics let
# the LLM invent a new phrasing per message and paraphrases never collapse.
# The deterministic fallback (_TOPIC_RULES / _system_event) emits the same set.
CanonicalTopic = Literal[
    "login / authentication failure",
    "billing / payment problem",
    "service outage / availability",
    "performance / latency",
    "product error / bug",
    "onboarding / setup blocker",
    "feature / integration gap",
    "churn risk / cancellation",
    "usage decline / low engagement",
    "positive feedback",
    "casual chatter",
    "general question",
    "general message",
]


class EventEnrichment(BaseModel):
    category: Category = Field(description="Best single category for the message.")
    sentiment: float = Field(description="-1.0 very negative .. 1.0 very positive", ge=-1.0, le=1.0)
    is_actionable: bool = Field(description="True if this needs FDE follow-up; False for casual/praise chit-chat.")
    canonical_topic: CanonicalTopic = Field(description="The single closest topic bucket. Paraphrases of the same underlying issue MUST map to the same bucket so they de-duplicate.")
    severity: int = Field(description="1 trivial .. 5 critical (outage/payment failure/churn).", ge=1, le=5)


_ENRICH_SYSTEM = """You classify a single customer message from a B2B SaaS support channel.
Return structured fields used to detect account risk.

Guidance:
- category: pick the dominant intent. 'casual' = greetings/social chit-chat with no request.
- sentiment: emotional tone toward the product/company, not politeness.
- is_actionable: false for praise and casual chit-chat; true for anything an FDE should follow up on.
- canonical_topic: pick the SINGLE closest bucket from the allowed list. This is a grouping key,
  so every paraphrase of one underlying issue must map to the exact same bucket. For example
  "dashboard is down", "still down on our end", and "been down 30 min, blocking the team" are all
  "service outage / availability"; "login is broken"/"can't log in"/"any update on login?" are all
  "login / authentication failure".
- severity: 5 for outages, repeated/unresolved blockers, failed payments, churn threats; 1 for minor questions."""


# --- Deterministic fallback --------------------------------------------------

# Ordered keyword -> (category, canonical_topic, base_severity). First match wins.
_TOPIC_RULES: list[tuple[re.Pattern, str, str, int]] = [
    (re.compile(r"\b(log ?in|signin|sign in|sign-in|authenticat|password|sso|2fa|mfa)\b", re.I),
     "complaint", "login / authentication failure", 4),
    (re.compile(r"\b(payment|invoice|charged?|charge|card|billing|refund|declin|subscription)\b", re.I),
     "billing", "billing / payment problem", 5),
    (re.compile(r"\b(down|outage|offline|503|500|cannot reach|can't reach|unavailable)\b", re.I),
     "complaint", "service outage / availability", 5),
    (re.compile(r"\b(slow|latency|lagg?y|timeout|timing out|performance|spinning)\b", re.I),
     "complaint", "performance / latency", 3),
    (re.compile(r"\b(error|bug|broken|crash|fails?|failing|not working|doesn'?t work|exception|stack ?trace)\b", re.I),
     "complaint", "product error / bug", 3),
    (re.compile(r"\b(onboard|kickoff|kick-off|getting started|set ?up|implementation|go[- ]?live|provision)\b", re.I),
     "onboarding", "onboarding / setup blocker", 3),
    (re.compile(r"\b(export|api|webhook|integration|sso|permission|feature|missing|support for|can you add)\b", re.I),
     "question", "feature / integration gap", 2),
    (re.compile(r"\b(cancel|churn|switch|competitor|alternative|reconsider|not renew|evaluat)\b", re.I),
     "complaint", "churn risk / cancellation", 5),
]

_POS = re.compile(r"\b(thanks|thank you|great|awesome|love|amazing|appreciate|perfect|nice|excellent|works now|fixed|resolved)\b|🎉|🙏|😀|👍", re.I)
_NEG = re.compile(r"\b(broken|can'?t|cannot|won'?t|frustrat|annoy|angry|terrible|awful|unacceptable|still|urgent|asap|blocked|blocker|down|fail|failing|error|bug|slow|disappoint|ridiculous|wtf)\b|😡|😤|👎", re.I)
_CASUAL = re.compile(r"^(hi|hey|hello|good (morning|afternoon|evening)|happy friday|gm|yo|lol|haha|🎉)\b", re.I)


def _fallback(text: str) -> EventEnrichment:
    t = text.strip()
    low = t.lower()

    pos = len(_POS.findall(t))
    neg = len(_NEG.findall(t))
    sentiment = max(-1.0, min(1.0, (pos - neg) / 3.0))

    category = "other"
    canonical_topic = ""
    severity = 1
    for pattern, cat, topic, sev in _TOPIC_RULES:
        if pattern.search(t):
            category, canonical_topic, severity = cat, topic, sev
            break

    if category == "other":
        if _CASUAL.match(low):
            category = "casual"
            canonical_topic = "casual chatter"
        elif pos and not neg:
            # Positive feedback with no issue keywords and no negativity -> praise.
            category = "praise"
            canonical_topic = "positive feedback"
        elif "?" in t:
            category = "question"
            canonical_topic = "general question"
        else:
            canonical_topic = "general message"

    # Repetition / urgency cues nudge severity up.
    if re.search(r"\b(still|any update|third time|asap|urgent|blocked)\b", low):
        severity = min(5, severity + 1)
        sentiment = min(sentiment, -0.3)

    is_actionable = category not in {"praise", "casual"} and not (sentiment >= 0.2 and category in {"question"} and severity <= 1)
    if category in {"praise", "casual"}:
        is_actionable = False

    return EventEnrichment(
        category=category,
        sentiment=round(sentiment, 2),
        is_actionable=is_actionable,
        canonical_topic=canonical_topic or "general message",
        severity=severity,
    )


def enrich_text(text: str, kind: str = "message") -> EventEnrichment:
    """Classify one message. Tries the LLM, falls back to deterministic rules."""
    # System/bot events (payment_failed, usage_drop) are already structured signals.
    if kind == "system":
        return _system_event(text)

    result = structured(
        model=config.ENRICH_MODEL,
        system=_ENRICH_SYSTEM,
        user=text,
        schema=EventEnrichment,
        max_tokens=300,
    )
    return result or _fallback(text)


def _system_event(text: str) -> EventEnrichment:
    """Map bot/system posts to high-signal enrichments deterministically."""
    low = text.lower()
    if "payment" in low or "invoice" in low or "charge" in low:
        return EventEnrichment(category="billing", sentiment=-0.6, is_actionable=True,
                               canonical_topic="billing / payment problem", severity=5)
    if "usage" in low or "drop" in low or "inactiv" in low:
        return EventEnrichment(category="usage", sentiment=-0.4, is_actionable=True,
                               canonical_topic="usage decline / low engagement", severity=4)
    return _fallback(text)
