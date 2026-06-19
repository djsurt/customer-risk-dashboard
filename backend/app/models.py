"""SQLModel tables: customer, event, issue, customer_health.

The event schema mirrors a Slack message (channel/user/ts/text/thread_ts) so a
real Slack Events API receiver would be a drop-in replacement for the simulator.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Column
from sqlalchemy import JSON as SA_JSON
from sqlmodel import Field, SQLModel

from app.clock import utcnow


class Customer(SQLModel, table=True):
    __tablename__ = "customer"

    id: Optional[int] = Field(default=None, primary_key=True)
    external_id: str = Field(index=True, unique=True)  # e.g. slack channel id
    name: str
    plan: str = "growth"
    segment: str = "smb"
    created_at: datetime = Field(default_factory=utcnow)


class Event(SQLModel, table=True):
    __tablename__ = "event"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: int = Field(foreign_key="customer.id", index=True)

    # Raw Slack-shaped payload
    source: str = "slack"
    kind: str = "message"  # 'message' | 'system' (bot posts: payment_failed, usage_drop, ...)
    author: str = ""
    text: str = ""
    ts: datetime = Field(default_factory=utcnow, index=True)
    thread_ts: Optional[str] = None
    raw_json: dict = Field(default_factory=dict, sa_column=Column(SA_JSON))

    # Enrichment (filled by pipeline.enrich)
    enriched: bool = False
    category: Optional[str] = None          # complaint | question | praise | billing | usage | onboarding | casual
    sentiment: Optional[float] = None       # -1.0 (negative) .. 1.0 (positive)
    is_actionable: Optional[bool] = None
    canonical_topic: Optional[str] = None    # short noun phrase used for clustering
    severity: Optional[int] = None           # 1 (trivial) .. 5 (critical)

    # Grouping (filled by pipeline.group)
    issue_id: Optional[int] = Field(default=None, foreign_key="issue.id", index=True)


class Issue(SQLModel, table=True):
    __tablename__ = "issue"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: int = Field(foreign_key="customer.id", index=True)
    title: str                               # canonical, de-duplicated label
    category: Optional[str] = None
    status: str = "open"                     # open | ack | resolved
    severity: int = 1
    mention_count: int = 1
    first_seen: datetime = Field(default_factory=utcnow)
    last_seen: datetime = Field(default_factory=utcnow)
    centroid: list = Field(default_factory=list, sa_column=Column(SA_JSON))  # running-mean embedding


class CustomerHealth(SQLModel, table=True):
    __tablename__ = "customer_health"

    customer_id: int = Field(foreign_key="customer.id", primary_key=True)
    risk_level: str = "low"                  # low | medium | high
    risk_score: float = 0.0
    explanation: str = ""
    top_signal: str = ""
    next_action: str = ""
    signals: dict = Field(default_factory=dict, sa_column=Column(SA_JSON))  # transparent breakdown
    computed_at: datetime = Field(default_factory=utcnow)
