"""Step 4: one guarded client for both local and hosted OpenAI-compatible endpoints."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import openai

from .step01_config import Settings
from .step02_tracing import Tracer
from .step03_guardrails import ModelUnavailable, check_budget, retry

TRANSIENT = (openai.APITimeoutError, openai.APIConnectionError,
             openai.RateLimitError, openai.InternalServerError)


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class ChatClient:
    def __init__(self, base_url: str, api_key: str, model: str,
                 settings: Settings, tracer: Tracer) -> None:
        self.model = model
        self.settings = settings
        self.tracer = tracer
        # max_retries=0: retries happen in our own loop so that each one is logged.
        self._sdk = openai.OpenAI(base_url=base_url, api_key=api_key,
                                  timeout=settings.timeout_s, max_retries=0)

    def complete(self, messages: list[dict[str, str]],
                 extra_body: dict[str, Any] | None = None) -> Completion:
        cfg = self.settings
        check_budget(messages, cfg.max_output_tokens, cfg.token_budget, self.tracer)

        def call() -> Completion:
            start = time.perf_counter()
            res = self._sdk.chat.completions.create(
                model=self.model, messages=messages, temperature=0,
                max_tokens=cfg.max_output_tokens, extra_body=extra_body)
            usage = res.usage
            return Completion(
                text=res.choices[0].message.content or "", model=self.model,
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                latency_s=time.perf_counter() - start)

        try:
            result = retry(call, TRANSIENT, cfg.max_attempts, cfg.backoff_s, self.tracer)
        except openai.APIStatusError as exc:  # e.g. 401 or unknown model: do not retry
            self.tracer.record("api_error", status=exc.status_code, model=self.model)
            raise ModelUnavailable(f"HTTP {exc.status_code} from {self.model}") from exc
        self.tracer.record("model_call", model=self.model, messages=messages, output=result.text,
                           prompt_tokens=result.prompt_tokens,
                           completion_tokens=result.completion_tokens,
                           latency_s=round(result.latency_s, 3))
        return result


def local_client(s: Settings, tracer: Tracer) -> ChatClient:
    return ChatClient(s.local_base_url, s.local_api_key, s.local_model, s, tracer)


def hosted_client(s: Settings, tracer: Tracer) -> ChatClient:
    if not s.hosted_api_key:
        raise ModelUnavailable("OPENAI_API_KEY is not set")
    return ChatClient(s.hosted_base_url, s.hosted_api_key, s.hosted_model, s, tracer)
