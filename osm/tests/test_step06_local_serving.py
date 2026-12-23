import pytest

from src.step03_guardrails import ModelUnavailable
from src.step06_local_serving import ask_local
from tests.stub_server import StubServer


def test_success(make):
    with StubServer("hello") as srv:
        assert ask_local("hi", *make(srv.url)).text == "hello"


def test_server_down_fails_gracefully(make):
    settings, tracer = make("http://127.0.0.1:9/v1")
    with pytest.raises(ModelUnavailable):
        ask_local("hi", settings, tracer)
    assert [e["event"] for e in tracer.events].count("transient_error") == 3
