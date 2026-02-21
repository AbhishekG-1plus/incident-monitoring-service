"""Data models for the status page tracker."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class IncidentUpdate:
    """A single update within an incident timeline."""

    incident_id: str
    status: str  # e.g. "Investigating", "Identified", "Monitoring", "Resolved"
    body: str
    created_at: datetime


@dataclass
class Incident:
    """An incident from a status page."""

    id: str
    title: str
    status: str
    affected_components: list[str]
    latest_message: str
    updated_at: datetime
    link: str


@dataclass
class StatusPageConfig:
    """Configuration for a single status page to monitor."""

    name: str
    feed_url: str
    poll_interval_seconds: int = 30

    def __str__(self) -> str:
        return f"{self.name} ({self.feed_url})"
