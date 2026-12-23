"""Step 2: structured JSON traces for every model and tool call."""
from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Any

log = logging.getLogger("osm")


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)


class Tracer:
    """Collects events for one run and rewrites the trace file after each event."""

    def __init__(self, run_name: str, trace_dir: Path) -> None:
        self.run_id = uuid.uuid4().hex[:8]
        self.run_name = run_name
        self.events: list[dict[str, Any]] = []
        trace_dir.mkdir(parents=True, exist_ok=True)
        self.path = trace_dir / f"{run_name}-{self.run_id}.json"

    def record(self, event: str, **data: Any) -> None:
        self.events.append({"ts": round(time.time(), 3), "event": event, **data})
        body = {"run_id": self.run_id, "run_name": self.run_name, "events": self.events}
        self.path.write_text(json.dumps(body, indent=2, default=str), encoding="utf-8")
        log.info("%s %s", event, json.dumps(data, default=str)[:300])
