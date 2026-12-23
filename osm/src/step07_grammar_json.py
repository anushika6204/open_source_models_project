"""Task 2: grammar-constrained JSON, without response_format.

GRAMMAR_BACKEND=llamacpp or vllm sends a grammar so the server masks illegal tokens.
GRAMMAR_BACKEND=none (e.g. Ollama's OpenAI endpoint) is prompt + validate + repair only,
which is NOT grammar-constrained decoding.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .step01_config import Settings
from .step02_tracing import Tracer, setup_logging
from .step03_guardrails import (GuardrailError, StepLimitExceeded, ValidationFailed,
                                quarantine)
from .step04_llm_client import ChatClient, local_client
from .step05_validation import ANSWER_SCHEMA, parse_strict

# GBNF for exactly {"answer": <non-empty string>, "confidence": <0..1>}
GRAMMAR = r'''
root ::= "{" ws "\"answer\"" ws ":" ws string ws "," ws "\"confidence\"" ws ":" ws conf ws "}"
string ::= "\"" char char* "\""
char ::= [^"\\\x00-\x1F] | "\\" ["\\/bfnrt]
conf ::= "0" ("." [0-9] [0-9]?)? | "1" (".0")?
ws ::= [ \t\n]?
'''

SYSTEM = ('Reply with ONE JSON object only, no other text: '
          '{"answer": "<string>", "confidence": <number from 0 to 1>}')


def grammar_body(backend: str) -> dict[str, Any] | None:
    bodies = {"llamacpp": {"grammar": GRAMMAR},
              "vllm": {"structured_outputs": {"grammar": GRAMMAR}},
              "none": None}
    if backend not in bodies:
        raise ValidationFailed(f"unknown GRAMMAR_BACKEND {backend!r}")
    return bodies[backend]


def generate_json(question: str, client: ChatClient, schema: dict[str, Any] = ANSWER_SCHEMA,
                  system: str = SYSTEM) -> dict[str, Any]:
    """Return schema-valid JSON or raise; at most max_steps model calls."""
    cfg, tracer = client.settings, client.tracer
    extra = grammar_body(cfg.grammar_backend)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    for step in range(1, cfg.max_steps + 1):
        raw = client.complete(messages, extra_body=extra).text
        try:
            data = parse_strict(raw, schema)
            tracer.record("validated", step=step)
            return data
        except ValidationFailed as exc:
            quarantine(raw, str(exc), tracer)
            messages = messages[:2] + [
                {"role": "assistant", "content": raw[:500]},
                {"role": "user", "content": f"Invalid: {exc}. Send only the corrected JSON object."}]
    tracer.record("step_limit_reached", limit=cfg.max_steps)
    raise StepLimitExceeded(f"step limit of {cfg.max_steps} reached without valid JSON")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", default="What is the capital of Japan?")
    args = parser.parse_args()
    setup_logging()
    settings = Settings()
    tracer = Tracer("task2-json", settings.trace_dir)
    try:
        data = generate_json(args.question, local_client(settings, tracer))
    except GuardrailError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"GRAMMAR_BACKEND: {settings.grammar_backend}\n{json.dumps(data)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
