import pytest

from src.step03_guardrails import ModelUnavailable
from src.step04_llm_client import local_client
from tests.stub_server import StubServer

MSG = [{"role": "user", "content": "hi"}]


def test_retry_then_success(make):
    with StubServer(500, 429, "ok") as srv:
        assert local_client(*make(srv.url)).complete(MSG).text == "ok"
    assert len(srv.requests) == 3


def test_timeout_fires(make):
    with StubServer(("sleep", 1.0)) as srv:
        settings, tracer = make(srv.url, timeout_s=0.2, max_attempts=1)
        with pytest.raises(ModelUnavailable, match="APITimeoutError"):
            local_client(settings, tracer).complete(MSG)


def test_client_error_is_not_retried(make):
    with StubServer(401) as srv:
        with pytest.raises(ModelUnavailable):
            local_client(*make(srv.url)).complete(MSG)
    assert len(srv.requests) == 1
