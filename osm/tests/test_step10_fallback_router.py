import pytest

from src.step03_guardrails import BudgetExceeded, ModelUnavailable
from src.step10_fallback_router import route
from tests.stub_server import StubServer

SURE = '{"answer": "56", "confidence": 0.95}'
UNSURE = '{"answer": "54", "confidence": 0.2}'


def test_confident_local_answer_is_kept(make):
    with StubServer(SURE) as local, StubServer(SURE) as hosted:
        assert route("q", *make(local.url, hosted.url)).source == "local"
    assert hosted.requests == []


@pytest.mark.parametrize("local_reply", [UNSURE, "garbage", 500])
def test_falls_back(make, local_reply):
    with StubServer(local_reply) as local, StubServer(SURE) as hosted:
        assert route("q", *make(local.url, hosted.url)).source == "hosted"


def test_both_fail(make):
    with StubServer("garbage") as local:
        with pytest.raises(ModelUnavailable):
            route("q", *make(local.url, hosted_api_key=""))


def test_over_budget_is_not_sent_anywhere(make):
    with StubServer(SURE) as local, StubServer(SURE) as hosted:
        with pytest.raises(BudgetExceeded):
            route("x" * 9000, *make(local.url, hosted.url))
    assert local.requests == [] and hosted.requests == []
