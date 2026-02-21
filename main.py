"""Entry point for the status page tracker.

Runs all configured status page monitors concurrently using asyncio.

Usage:
    python main.py                      # Monitor with defaults (30s interval)
    python main.py --interval 10        # Custom poll interval in seconds
    python main.py --once               # Single poll (useful for testing)
"""

import argparse
import asyncio
import logging
import sys

import aiohttp

from config import STATUS_PAGES
from monitor import StatusPageMonitor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


async def run_monitors(poll_interval: int | None = None, once: bool = False) -> None:
    """Launch all status page monitors concurrently.

    Args:
        poll_interval: Override the default poll interval (seconds).
        once: If True, poll each page once and exit.
    """
    pages = STATUS_PAGES
    if not pages:
        logger.error("No status pages configured. Edit config.py to add pages.")
        return

    # Apply interval override if provided
    if poll_interval is not None:
        for page in pages:
            page.poll_interval_seconds = poll_interval

    monitors = [StatusPageMonitor(page) for page in pages]

    connector = aiohttp.TCPConnector(limit=100, limit_per_host=10)
    async with aiohttp.ClientSession(connector=connector) as session:
        if once:
            # Single poll mode: poll each monitor once
            for monitor in monitors:
                await monitor.poll_once(session)
            logger.info("Single poll complete.")
        else:
            # Continuous monitoring: run all monitors concurrently
            page_names = ", ".join(p.name for p in pages)
            logger.info("Monitoring %d status page(s): %s", len(pages), page_names)
            logger.info("Press Ctrl+C to stop.")
            print()

            tasks = [
                asyncio.create_task(monitor.run(session)) for monitor in monitors
            ]
            try:
                await asyncio.gather(*tasks)
            except asyncio.CancelledError:
                logger.info("Shutting down monitors...")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Track status page incidents in real time."
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Poll interval in seconds (default: 30)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Poll once and exit (useful for testing)",
    )
    args = parser.parse_args()

    try:
        asyncio.run(run_monitors(poll_interval=args.interval, once=args.once))
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()
