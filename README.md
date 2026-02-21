# Status Page Tracker

A lightweight Python service that monitors the [OpenAI Status Page](https://status.openai.com/) (and any other Atom/RSS-based status page) for new incidents, outages, or degradation updates — and prints them to the console in real time.

## Architecture

```
┌────────────────────────────────────────────────┐
│  Orchestrator (asyncio.gather)                 │
│                                                │
│  ┌──────────────────┐  ┌──────────────────┐    │
│  │ Monitor: OpenAI  │  │ Monitor: ...     │    │
│  │                  │  │                  │    │
│  │ 1. Fetch feed    │  │ (same logic)     │    │
│  │ 2. Hash check    │  │                  │    │
│  │ 3. Parse if new  │  │                  │    │
│  │ 4. Diff vs seen  │  │                  │    │
│  │ 5. Print new     │  │                  │    │
│  │ 6. Sleep         │  │                  │    │
│  └──────────────────┘  └──────────────────┘    │
└────────────────────────────────────────────────┘
```

**Key design choices:**

- **Atom/RSS feeds** as the data source — the standard machine-readable interface that status pages expose. No scraping, no auth required.
- **Content hashing** for change detection — SHA-256 hash of the feed body. If unchanged, skip all parsing (O(1) per poll cycle when idle).
- **Seen-incident tracking** — on first run, all existing incidents are recorded silently. Only genuinely new or updated incidents produce output.
- **asyncio + aiohttp** — single-threaded concurrency scales to 100+ status pages with minimal resources and connection pooling.

## Quick Start

### Prerequisites

- Python 3.11+

### Install & Run

```bash
# Install dependencies
pip install -r requirements.txt

# Run the CLI monitor (continuous)
python main.py

# Run with a custom poll interval (e.g. 10 seconds)
python main.py --interval 10

# Single poll and exit (useful for testing)
 source .venv/bin/activate && python main.py --once
```

### Run as a Web Server

```bash
# Start the FastAPI server (monitors run as background tasks)
uvicorn server:app --host 0.0.0.0 --port 8000
```

Endpoints:
- `GET /health` — Health check with uptime and monitoring info
- `GET /incidents` — Recently detected incidents (last 50)

### Docker

```bash
docker build -t status-tracker .
docker run -p 8000:8000 status-tracker
```

## Output Example

```
[2026-02-20 22:44:27] Incident: Increased latency in ChatGPT for some users
  Source: OpenAI
  Product: Conversations
  Status: Resolved - All impacted services have now fully recovered.
```

## Adding More Status Pages

Edit `config.py` to add any status page that exposes an Atom or RSS feed:

```python
STATUS_PAGES = [
    StatusPageConfig(
        name="OpenAI",
        feed_url="https://status.openai.com/history.atom",
    ),
    StatusPageConfig(
        name="Anthropic",
        feed_url="https://status.anthropic.com/history.atom",
    ),
    StatusPageConfig(
        name="GitHub",
        feed_url="https://www.githubstatus.com/history.atom",
    ),
]
```

No code changes needed — just URLs.

## Project Structure

```
├── main.py            # CLI entry point (asyncio runner)
├── server.py          # FastAPI web server with background monitors
├── monitor.py         # StatusPageMonitor (async fetch + hash + diff)
├── parser.py          # Atom/RSS feed parsing and field extraction
├── models.py          # Data classes (Incident, StatusPageConfig)
├── config.py          # Status page list (add providers here)
├── requirements.txt   # Python dependencies
├── Dockerfile         # Container image for deployment
└── README.md          # This file
```
