"""Async status page monitor with content-hash change detection."""

import asyncio
import hashlib
import logging
from datetime import datetime, timezone

import aiohttp

from models import Incident, StatusPageConfig
from parser import parse_feed

logger = logging.getLogger(__name__)


def _content_hash(content: str) -> str:
    """Return a SHA-256 hex digest of the content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _format_incident(config_name: str, incident: Incident) -> str:
    """Format an incident for console output."""
    timestamp = incident.updated_at.strftime("%Y-%m-%d %H:%M:%S")
    components = ", ".join(incident.affected_components) if incident.affected_components else "General"

    lines = [
        f"[{timestamp}] Incident: {incident.title}",
        f"  Source: {config_name}",
        f"  Product: {components}",
        f"  Status: {incident.status} - {incident.latest_message}",
    ]
    return "\n".join(lines)


class StatusPageMonitor:
    """Monitors a single status page's Atom feed for new incidents/updates.

    Uses content hashing to skip parsing when the feed hasn't changed,
    and tracks seen incident IDs + update timestamps to only report
    genuinely new or updated incidents.
    """

    def __init__(self, config: StatusPageConfig) -> None:
        self.config = config
        self._last_hash: str | None = None
        self._seen_incidents: dict[str, datetime] = {}
        self._initialized = False

    async def _fetch_feed(self, session: aiohttp.ClientSession) -> str | None:
        """Fetch the Atom feed content. Returns None on error."""
        try:
            async with session.get(
                self.config.feed_url,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                if response.status == 200:
                    return await response.text()
                logger.warning(
                    "%s: HTTP %d from feed", self.config.name, response.status
                )
                return None
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            logger.warning("%s: Feed fetch error: %s", self.config.name, e)
            return None

    def _detect_new_incidents(
        self, incidents: list[Incident]
    ) -> list[Incident]:
        """Compare incidents against seen state. Return only new/updated ones."""
        new_or_updated: list[Incident] = []

        for incident in incidents:
            prev_updated = self._seen_incidents.get(incident.id)
            if prev_updated is None or incident.updated_at > prev_updated:
                new_or_updated.append(incident)

        # Update seen state for ALL current incidents
        for incident in incidents:
            self._seen_incidents[incident.id] = incident.updated_at

        return new_or_updated

    async def poll_once(self, session: aiohttp.ClientSession) -> list[Incident]:
        """Perform a single poll cycle. Returns list of new/updated incidents."""
        feed_content = await self._fetch_feed(session)
        if feed_content is None:
            return []

        # Content hash check -- skip parsing if feed is unchanged
        content_hash = _content_hash(feed_content)
        if content_hash == self._last_hash:
            logger.debug("%s: Feed unchanged (hash match)", self.config.name)
            return []
        self._last_hash = content_hash

        # Feed changed -- parse it
        incidents = parse_feed(feed_content)
        if not incidents:
            return []

        if not self._initialized:
            # First run: record all current incidents as "seen" without printing
            for incident in incidents:
                self._seen_incidents[incident.id] = incident.updated_at
            self._initialized = True
            logger.info(
                "%s: Initialized with %d existing incidents",
                self.config.name,
                len(incidents),
            )
            return []

        return self._detect_new_incidents(incidents)

    async def run(self, session: aiohttp.ClientSession) -> None:
        """Run the monitor loop indefinitely."""
        logger.info(
            "%s: Starting monitor (poll every %ds)",
            self.config.name,
            self.config.poll_interval_seconds,
        )

        while True:
            try:
                new_incidents = await self.poll_once(session)
                for incident in new_incidents:
                    output = _format_incident(self.config.name, incident)
                    print(output)
                    print()  # blank line separator
            except Exception:
                logger.exception("%s: Unexpected error in poll cycle", self.config.name)

            await asyncio.sleep(self.config.poll_interval_seconds)
