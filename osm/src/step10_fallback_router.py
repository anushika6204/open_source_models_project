"""Task 5: use the local model; fall back to hosted on low confidence or invalid output."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass

from .step01_config import Settings
from .step02_tracing import Tracer, setup_logging
from .step03_guardrails import (BudgetExceeded, GuardrailError, ModelUnavailable,
                                StepLimitExceeded)
from .step04_llm_client import hosted_client, local_client
from .step07_grammar_json import generate_json


@dataclass(frozen=True)
class Routed:
    answer: str
    confidence: float
    source: str
    reason: str


def route(question: str, settings: Settings, tracer: Tracer) -> Routed:
    """Confidence is self-reported by the model, so treat it as a weak signal."""
    try:
        data = generate_json(question, local_client(settings, tracer))
        if data["confidence"] >= settings.min_confidence:
            tracer.record("route", source="local", reason="accepted")
            return Routed(data["answer"], data["confidence"], "local", "accepted")
        reason = f"low confidence {data['confidence']}"
    except BudgetExceeded:
        raise  # an over-budget request must not be sent anywhere else
    except (ModelUnavailable, StepLimitExceeded) as exc:
        reason = str(exc)
    tracer.record("route", source="hosted", reason=reason)
    # The grammar extension is for the local server only.
    hosted_settings = Settings(**{**settings.__dict__, "grammar_backend": "none"})
    data = generate_json(question, hosted_client(hosted_settings, tracer))
    return Routed(data["answer"], data["confidence"], "hosted", reason)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default="What is 7 * 8?")
    args = parser.parse_args()
    setup_logging()
    settings = Settings()
    tracer = Tracer("task5-router", settings.trace_dir)
    try:
        result = route(args.question, settings, tracer)
    except GuardrailError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(asdict(result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
