"""FastAPI server wrapping the status page monitor.

Provides:
  - /health endpoint for uptime checks
  - /incidents endpoint to view recently detected incidents
  - Background task running the monitors continuously

Usage:
    uvicorn server:app --host 0.0.0.0 --port 8000
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from collections import deque
from datetime import datetime, timezone

import aiohttp
from fastapi import FastAPI

from config import STATUS_PAGES
from models import Incident
from monitor import StatusPageMonitor, _format_incident

logger = logging.getLogger(__name__)

# Store recent incidents for the /incidents endpoint (last 50)
_recent_incidents: deque[dict] = deque(maxlen=50)
_start_time: datetime | None = None


class WebStatusPageMonitor(StatusPageMonitor):
    """Extended monitor that also stores incidents for the web API."""

    async def run(self, session: aiohttp.ClientSession) -> None:
        """Run the monitor loop, storing results for the API."""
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
                    print()

                    # Store for API
                    _recent_incidents.appendleft(
                        {
                            "source": self.config.name,
                            "incident_id": incident.id,
                            "title": incident.title,
                            "status": incident.status,
                            "affected_components": incident.affected_components,
                            "message": incident.latest_message,
                            "updated_at": incident.updated_at.isoformat(),
                            "link": incident.link,
                            "detected_at": datetime.now(timezone.utc).isoformat(),
                        }
                    )
            except Exception:
                logger.exception(
                    "%s: Unexpected error in poll cycle", self.config.name
                )

            await asyncio.sleep(self.config.poll_interval_seconds)


async def _run_all_monitors() -> None:
    """Run all configured monitors concurrently."""
    monitors = [WebStatusPageMonitor(page) for page in STATUS_PAGES]
    connector = aiohttp.TCPConnector(limit=100, limit_per_host=10)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [asyncio.create_task(m.run(session)) for m in monitors]
        await asyncio.gather(*tasks)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start background monitors on app startup."""
    global _start_time
    _start_time = datetime.now(timezone.utc)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    page_names = ", ".join(p.name for p in STATUS_PAGES)
    logger.info("Starting monitors for: %s", page_names)

    task = asyncio.create_task(_run_all_monitors())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Status Page Tracker",
    description="Monitors status pages and reports new incidents in real time.",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "uptime_since": _start_time.isoformat() if _start_time else None,
        "monitoring": [p.name for p in STATUS_PAGES],
        "total_incidents_detected": len(_recent_incidents),
    }


@app.get("/incidents")
async def incidents():
    """Return recently detected incidents."""
    return {
        "count": len(_recent_incidents),
        "incidents": list(_recent_incidents),
    }
