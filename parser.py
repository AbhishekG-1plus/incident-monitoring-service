"""Atom/RSS feed parser for status page incidents."""

import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Optional

import feedparser

from models import Incident


class _HTMLTextExtractor(HTMLParser):
    """Minimal HTML-to-text converter for feed content."""

    def __init__(self) -> None:
        super().__init__()
        self._pieces: list[str] = []

    def handle_data(self, data: str) -> None:
        self._pieces.append(data)

    def get_text(self) -> str:
        return " ".join(self._pieces).strip()


def _html_to_text(html: str) -> str:
    """Strip HTML tags and return plain text."""
    extractor = _HTMLTextExtractor()
    extractor.feed(html)
    return extractor.get_text()


def _extract_status(html_content: str) -> str:
    """Extract the status line from feed entry HTML content.

    Content typically looks like:
      <b>Status: Resolved</b><br/>message text<br/><b>Affected components</b>...
    """
    # Try to find "Status: XYZ" pattern
    match = re.search(r"Status:\s*(\w[\w\s]*\w)", html_content)
    if match:
        return match.group(1).strip()
    return "Unknown"


def _extract_affected_components(html_content: str) -> list[str]:
    """Extract affected component names from feed entry HTML.

    Content contains: <li>ComponentName (Status)</li>
    """
    components = re.findall(r"<li>\s*(.+?)\s*</li>", html_content)
    # Clean: "Conversations (Operational)" -> "Conversations"
    cleaned = []
    for comp in components:
        # Remove the trailing status in parentheses, e.g. "(Operational)"
        name = re.sub(r"\s*\([\w\s]+\)\s*$", "", comp).strip()
        if name:
            cleaned.append(name)
    return cleaned


def _extract_message(html_content: str) -> str:
    """Extract the human-readable status message from HTML content.

    Strips the Status: line and Affected components section,
    leaving just the message body.
    """
    # Remove the Status: bold line
    text = re.sub(r"<b>Status:.*?</b>", "", html_content)
    # Remove the Affected components section entirely
    text = re.sub(r"<b>Affected components</b>.*", "", text, flags=re.DOTALL)
    # Convert remaining HTML to text
    text = _html_to_text(text)
    # Clean up whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else "No details provided"


def _parse_datetime(dt_str: str) -> datetime:
    """Parse an ISO 8601 / RFC date string into a UTC datetime."""
    # feedparser provides time_struct, but we also handle raw strings
    try:
        # Handle "2026-02-20T22:44:27.567Z" and similar
        cleaned = dt_str.replace("Z", "+00:00")
        return datetime.fromisoformat(cleaned)
    except (ValueError, AttributeError):
        return datetime.now(timezone.utc)


def parse_feed(feed_content: str) -> list[Incident]:
    """Parse an Atom/RSS feed and return a list of Incident objects.

    Args:
        feed_content: Raw XML string of the Atom or RSS feed.

    Returns:
        List of Incident objects, most recently updated first.
    """
    feed = feedparser.parse(feed_content)
    incidents: list[Incident] = []

    for entry in feed.entries:
        entry_id = getattr(entry, "id", "") or getattr(entry, "guid", "")
        title = getattr(entry, "title", "Unknown Incident")
        link = getattr(entry, "link", "")

        # Get the HTML content (Atom uses content, RSS uses description)
        html_content = ""
        if hasattr(entry, "content") and entry.content:
            html_content = entry.content[0].get("value", "")
        elif hasattr(entry, "summary"):
            html_content = entry.summary
        elif hasattr(entry, "description"):
            html_content = entry.description

        status = _extract_status(html_content)
        components = _extract_affected_components(html_content)
        message = _extract_message(html_content)

        # Parse the updated/published date
        updated_str = getattr(entry, "updated", "") or getattr(
            entry, "published", ""
        )
        updated_at = _parse_datetime(updated_str)

        incidents.append(
            Incident(
                id=entry_id,
                title=title,
                status=status,
                affected_components=components,
                latest_message=message,
                updated_at=updated_at,
                link=link,
            )
        )

    return incidents
