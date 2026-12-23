import json

from src.step04_llm_client import local_client
from src.step09_benchmark import PROMPTS, run_target, save, summarise
from tests.stub_server import StubServer


def test_success(make, tmp_path):
    prompts = [{"id": 1, "prompt": "capital?", "expect": r"\bparis\b"}]
    with StubServer("Paris") as srv:
        rows = run_target("local", local_client(*make(srv.url)), prompts)
    save(rows, tmp_path)
    summary = summarise(rows)[0]
    assert summary["quality_pass_rate"] == 1.0 and summary["errors"] == 0
    assert (tmp_path / "benchmark_rows.csv").exists()


def test_failure_is_recorded_not_raised(make):
    prompts = [{"id": 1, "prompt": "q", "expect": "x"}]
    rows = run_target("local", local_client(*make("http://127.0.0.1:9/v1")), prompts)
    assert not rows[0].ok and summarise(rows)[0]["errors"] == 1


def test_there_are_20_prompts():
    assert len(json.loads(PROMPTS.read_text())) == 20
