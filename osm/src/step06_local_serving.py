"""Task 1: call a locally served model through the OpenAI SDK."""
from __future__ import annotations

import argparse
import sys

from .step01_config import Settings
from .step02_tracing import Tracer, setup_logging
from .step03_guardrails import GuardrailError, ValidationFailed, quarantine
from .step04_llm_client import Completion, local_client


def ask_local(prompt: str, settings: Settings, tracer: Tracer) -> Completion:
    if not prompt.strip():
        raise ValidationFailed("prompt is empty")
    result = local_client(settings, tracer).complete([{"role": "user", "content": prompt}])
    if not result.text.strip():
        quarantine(result.text, "empty model output", tracer)
        raise ValidationFailed("model returned empty output")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", default="In one sentence, what is quantisation?")
    args = parser.parse_args()
    setup_logging()
    settings = Settings()
    tracer = Tracer("task1-local", settings.trace_dir)
    try:
        result = ask_local(args.prompt, settings, tracer)
    except GuardrailError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"MODEL: {result.model}\nANSWER: {result.text}\nLATENCY: {result.latency_s:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
