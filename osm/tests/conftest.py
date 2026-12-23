from pathlib import Path

import pytest

from src.step01_config import Settings
from src.step02_tracing import Tracer


@pytest.fixture
def make(tmp_path: Path):
    """Build (settings, tracer) pointing at stub servers."""
    def build(local_url: str, hosted_url: str = "http://127.0.0.1:9/v1", **overrides):
        values = {"local_base_url": local_url, "hosted_base_url": hosted_url,
                  "hosted_api_key": "test-placeholder", "local_model": "stub-local",
                  "hosted_model": "stub-hosted", "backoff_s": 0.01, "timeout_s": 2.0,
                  "max_attempts": 3, "max_steps": 3, "token_budget": 2000,
                  "max_output_tokens": 256, "grammar_backend": "none",
                  "min_confidence": 0.7, "trace_dir": tmp_path}
        settings = Settings(**{**values, **overrides})
        return settings, Tracer("test", tmp_path)
    return build
