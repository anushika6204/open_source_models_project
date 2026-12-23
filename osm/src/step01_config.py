"""Step 1: configuration. Every value, including keys, comes from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    local_base_url: str = field(default_factory=lambda: _env("LOCAL_BASE_URL", "http://localhost:11434/v1"))
    local_model: str = field(default_factory=lambda: _env("LOCAL_MODEL", "qwen2.5:7b-instruct"))
    # Local servers ignore the key, but the SDK requires a non-empty string.
    local_api_key: str = field(default_factory=lambda: _env("LOCAL_API_KEY", "not-needed"), repr=False)
    hosted_base_url: str = field(default_factory=lambda: _env("HOSTED_BASE_URL", "https://api.openai.com/v1"))
    hosted_model: str = field(default_factory=lambda: _env("HOSTED_MODEL", "gpt-4o-mini"))
    hosted_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY", ""), repr=False)
    timeout_s: float = field(default_factory=lambda: float(_env("TIMEOUT_S", "60")))
    max_attempts: int = field(default_factory=lambda: int(_env("MAX_ATTEMPTS", "3")))
    backoff_s: float = field(default_factory=lambda: float(_env("BACKOFF_S", "1.0")))
    token_budget: int = field(default_factory=lambda: int(_env("TOKEN_BUDGET", "2000")))
    max_output_tokens: int = field(default_factory=lambda: int(_env("MAX_OUTPUT_TOKENS", "256")))
    max_steps: int = field(default_factory=lambda: int(_env("MAX_STEPS", "5")))
    grammar_backend: str = field(default_factory=lambda: _env("GRAMMAR_BACKEND", "none"))
    min_confidence: float = field(default_factory=lambda: float(_env("MIN_CONFIDENCE", "0.7")))
    trace_dir: Path = field(default_factory=lambda: Path(_env("TRACE_DIR", "traces")))
