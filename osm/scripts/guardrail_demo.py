"""Trigger every guardrail on purpose (fault injection against a stub server)."""
from __future__ import annotations

import os
from typing import Any

from src.step01_config import Settings
from src.step02_tracing import Tracer, setup_logging
from src.step03_guardrails import GuardrailError
from src.step04_llm_client import local_client
from src.step07_grammar_json import generate_json
from tests.stub_server import StubServer


def scenario(name: str, replies: list[Any], question: str = "hi", **overrides: Any) -> None:
    print(f"\n=== {name} ===", flush=True)
    with StubServer(*replies) as srv:
        values = {"local_base_url": srv.url, "backoff_s": 0.1, "max_steps": 2, **overrides}
        settings = Settings(**values)
        tracer = Tracer(f"guardrail-{name}", settings.trace_dir)
        try:
            print("RESULT:", generate_json(question, local_client(settings, tracer)), flush=True)
        except GuardrailError as exc:
            print(f"REFUSED: {type(exc).__name__}: {exc}", flush=True)


def main() -> None:
    setup_logging()
    os.environ.setdefault("TRACE_DIR", "traces")
    good = '{"answer": "ok", "confidence": 1}'
    scenario("step-limit", ["not json"])
    scenario("timeout", [("sleep", 1.0)], timeout_s=0.2, max_attempts=1)
    scenario("retry", [500, 429, good])
    scenario("token-budget", [good], question="x" * 9000)
    scenario("quarantine", ['{"answer": "x", "confidence": 7}', good])


if __name__ == "__main__":
    main()
