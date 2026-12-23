import pytest

from src.step03_guardrails import StepLimitExceeded, ValidationFailed
from src.step04_llm_client import local_client
from src.step08_tool_shim import calculator, parse_turn, run_agent
from tests.stub_server import StubServer

CALL = '{"action": "calculator", "args": {"expression": "23*19+4"}, "answer": ""}'
FINAL = '{"action": "final", "args": {}, "answer": "441"}'


def test_success_with_retry(make):
    with StubServer("Sure! I will calculate.", CALL, FINAL) as srv:
        assert run_agent("q", local_client(*make(srv.url))) == "441"
    assert srv.requests[2]["messages"][-1]["content"] == "TOOL_RESULT: 441"


def test_unknown_tool_is_never_run(make):
    with StubServer('{"action": "shell", "args": {}, "answer": ""}') as srv:
        with pytest.raises(StepLimitExceeded):
            run_agent("q", local_client(*make(srv.url)))


def test_wrong_args_rejected():
    with pytest.raises(ValidationFailed):
        parse_turn('{"action": "calculator", "args": {"x": "1"}, "answer": ""}')


@pytest.mark.parametrize("expr", ["__import__('os')", "2**999999", "a+1"])
def test_calculator_rejects_unsafe_input(expr):
    with pytest.raises(ValueError):
        calculator(expr)
