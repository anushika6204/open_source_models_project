import pytest

from src.step03_guardrails import StepLimitExceeded
from src.step04_llm_client import local_client
from src.step07_grammar_json import generate_json
from tests.stub_server import StubServer

GOOD = '{"answer": "Tokyo", "confidence": 0.9}'


def test_success_sends_grammar_and_no_response_format(make):
    with StubServer(GOOD) as srv:
        data = generate_json("q", local_client(*make(srv.url, grammar_backend="llamacpp")))
    assert data["answer"] == "Tokyo"
    assert "root ::=" in srv.requests[0]["grammar"]
    assert "response_format" not in srv.requests[0]


@pytest.mark.parametrize("bad", ["not json", "```json\n" + GOOD + "\n```",
                                 '{"answer": "x", "confidence": 7}',
                                 '{"answer": "x", "confidence": NaN}'])
def test_invalid_output_hits_step_limit(make, bad):
    settings, tracer = make("unused")
    with StubServer(bad) as srv:
        settings, tracer = make(srv.url)
        with pytest.raises(StepLimitExceeded):
            generate_json("q", local_client(settings, tracer))
    assert len(srv.requests) == 3
    assert list((settings.trace_dir / "quarantine").iterdir())
