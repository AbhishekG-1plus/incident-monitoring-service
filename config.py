"""Status page configurations.

Add new status pages here to monitor multiple providers concurrently.
Each entry just needs a name and an Atom/RSS feed URL.
"""

from models import StatusPageConfig

# Default poll interval in seconds
DEFAULT_POLL_INTERVAL = 30

# ── Status pages to monitor ──────────────────────────────────────────

STATUS_PAGES: list[StatusPageConfig] = [
    StatusPageConfig(
        name="OpenAI",
        feed_url="https://status.openai.com/history.atom",
        poll_interval_seconds=DEFAULT_POLL_INTERVAL,
    ),
    # ── Add more providers below ──────────────────────────────────────
    # StatusPageConfig(
    #     name="Anthropic",
    #     feed_url="https://status.anthropic.com/history.atom",
    #     poll_interval_seconds=DEFAULT_POLL_INTERVAL,
    # ),
    # StatusPageConfig(
    #     name="GitHub",
    #     feed_url="https://www.githubstatus.com/history.atom",
    #     poll_interval_seconds=DEFAULT_POLL_INTERVAL,
    # ),
]
