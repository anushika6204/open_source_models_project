"""Step 3: step limit, token budget, retry with backoff, quarantine."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Callable, TypeVar

from .step02_tracing import Tracer

T = TypeVar("T")


class GuardrailError(Exception):
    """Base class for controlled failures."""


class BudgetExceeded(GuardrailError):
    pass


class StepLimitExceeded(GuardrailError):
    pass


class ValidationFailed(GuardrailError):
    pass


class ModelUnavailable(GuardrailError):
    pass


def estimate_tokens(text: str) -> int:
    """Conservative estimate (about 3 characters per token); not a real tokenizer."""
    return math.ceil(len(text) / 3)


def check_budget(messages: list[dict[str, str]], max_output: int, budget: int, tracer: Tracer) -> None:
    needed = sum(estimate_tokens(m["content"]) + 4 for m in messages) + max_output
    if needed > budget:
        tracer.record("budget_rejected", needed_tokens=needed, budget=budget)
        raise BudgetExceeded(f"request needs about {needed} tokens, budget is {budget}")


def retry(call: Callable[[], T], transient: tuple[type[Exception], ...],
          attempts: int, backoff_s: float, tracer: Tracer) -> T:
    """Run call(); retry only transient errors, doubling the delay each time."""
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except transient as exc:
            tracer.record("transient_error", attempt=attempt, error=type(exc).__name__)
            if attempt == attempts:
                raise ModelUnavailable(f"gave up after {attempts} attempts: {type(exc).__name__}") from exc
            delay = backoff_s * 2 ** (attempt - 1)
            tracer.record("retry_backoff", next_attempt=attempt + 1, sleep_s=delay)
            time.sleep(delay)
    raise ModelUnavailable("no attempts configured")


def quarantine(raw: str, reason: str, tracer: Tracer) -> None:
    """Keep invalid model output for inspection. It is never returned to the caller."""
    folder: Path = tracer.path.parent / "quarantine"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{tracer.run_id}-{len(tracer.events)}.json"
    path.write_text(json.dumps({"reason": reason, "raw": raw}, indent=2), encoding="utf-8")
    tracer.record("quarantined", reason=reason, file=path.name)
