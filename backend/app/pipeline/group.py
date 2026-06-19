"""Grouping / de-duplication.

Each actionable event is embedded (locally, via fastembed) and attached to the
customer's most similar *open* issue when cosine similarity clears the threshold;
otherwise a new issue is opened. Near-duplicate phrasings therefore collapse into
one issue with a rising ``mention_count`` — the louder the signal, the higher risk.

If the embedding model can't load (e.g. fully offline first run), we fall back to
matching on the normalized ``canonical_topic`` string, which still de-duplicates
because enrichment normalizes paraphrases to a shared topic.
"""

from __future__ import annotations

import logging
import math
from functools import lru_cache
from typing import Optional

from sqlmodel import Session, select

from app import config
from app.models import Event, Issue

log = logging.getLogger("nixo.group")


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=config.EMBED_MODEL, cache_dir=config.FASTEMBED_CACHE)


def embed(text: str) -> Optional[list[float]]:
    """Return a unit-normalized embedding, or None if embeddings are unavailable."""
    try:
        vec = next(iter(_model().embed([text])))
        v = [float(x) for x in vec]
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]
    except Exception as exc:
        log.warning("Embedding unavailable (%s); using canonical-topic matching", exc)
        return None


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


def assign_issue(session: Session, event: Event) -> Issue:
    """Attach ``event`` to a matching open issue or create a new one. Mutates the DB."""
    topic = event.canonical_topic or event.text[:60]
    vec = embed(topic)

    open_issues = session.exec(
        select(Issue).where(Issue.customer_id == event.customer_id, Issue.status != "resolved")
    ).all()

    best: Optional[Issue] = None
    best_sim = 0.0
    for issue in open_issues:
        # Same canonical topic is a definitive match — paraphrases of one issue
        # share a bucket (see enrich.CanonicalTopic), so they always collapse,
        # regardless of how the embedding scores the wording. Embedding cosine is
        # the fuzzy secondary path for topics that differ but are near-duplicates.
        if issue.title.strip().lower() == topic.strip().lower():
            sim = 1.0
        elif vec and issue.centroid:
            sim = cosine(vec, issue.centroid)
        else:
            sim = 0.0
        if sim > best_sim:
            best_sim, best = sim, issue

    if best is not None and best_sim >= config.DEDUP_THRESHOLD:
        _attach(best, event, vec)
        session.add(best)
        event.issue_id = best.id
        session.add(event)
        return best

    issue = Issue(
        customer_id=event.customer_id,
        title=topic,
        category=event.category,
        status="open",
        severity=event.severity or 1,
        mention_count=1,
        first_seen=event.ts,
        last_seen=event.ts,
        centroid=vec or [],
    )
    session.add(issue)
    session.flush()  # assign issue.id
    event.issue_id = issue.id
    session.add(event)
    return issue


def _attach(issue: Issue, event: Event, vec: Optional[list[float]]) -> None:
    n = issue.mention_count
    if vec and issue.centroid and len(issue.centroid) == len(vec):
        issue.centroid = [(c * n + v) / (n + 1) for c, v in zip(issue.centroid, vec)]
    elif vec and not issue.centroid:
        issue.centroid = vec
    issue.mention_count = n + 1
    issue.severity = max(issue.severity, event.severity or 1)
    if event.ts > issue.last_seen:
        issue.last_seen = event.ts
    if event.ts < issue.first_seen:
        issue.first_seen = event.ts
