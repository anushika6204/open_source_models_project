"""Run every deliverable and save the output.

  --mode stub  no models needed; proves the pipeline only (NOT model results)
  --mode live  uses your real local server and hosted API
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.stub_server import StubServer  # noqa: E402

EVIDENCE = ROOT / "evidence"
CALL = '{"action": "calculator", "args": {"expression": "23*19+4"}, "answer": ""}'
FINAL = '{"action": "final", "args": {}, "answer": "441"}'
UNSURE = '{"answer": "54", "confidence": 0.2}'
SURE = '{"answer": "56", "confidence": 0.95}'


def run(name: str, args: list[str], env: dict[str, str] | None = None) -> int:
    proc = subprocess.run([sys.executable, *args], cwd=ROOT, text=True,
                          env={**os.environ, **(env or {})},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    shown = "$ python " + " ".join(args)
    (EVIDENCE / f"{name}.txt").write_text(
        f"{shown}\n{proc.stdout}exit code: {proc.returncode}\n", encoding="utf-8")
    print(f"{name}: exit {proc.returncode}")
    return proc.returncode


def stubbed(name: str, module: str, local: list, hosted: list | None = None) -> int:
    with StubServer(*local) as a, StubServer(*(hosted or ["unused"])) as b:
        env = {"LOCAL_BASE_URL": a.url, "HOSTED_BASE_URL": b.url, "LOCAL_MODEL": "stub-local",
               "HOSTED_MODEL": "stub-hosted", "OPENAI_API_KEY": "stub-placeholder",
               "GRAMMAR_BACKEND": "none"}
        return run(name, ["-m", module], env)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["stub", "live"], required=True)
    mode = parser.parse_args().mode
    EVIDENCE.mkdir(exist_ok=True)
    codes = []
    if mode == "stub":
        codes.append(stubbed("task1", "src.step06_local_serving", ["Stub reply (not a model)."]))
        codes.append(stubbed("task2", "src.step07_grammar_json",
                             ["Tokyo!", '{"answer": "Tokyo", "confidence": 0.9}']))
        codes.append(stubbed("task3", "src.step08_tool_shim", ["Let me think.", CALL, FINAL]))
        codes.append(stubbed("task4", "src.step09_benchmark", ["stub reply"], ["stub reply"]))
        codes.append(stubbed("task5", "src.step10_fallback_router", [UNSURE], [SURE]))
    else:
        for name, module in [("task1", "step06_local_serving"), ("task2", "step07_grammar_json"),
                             ("task3", "step08_tool_shim"), ("task4", "step09_benchmark"),
                             ("task5", "step10_fallback_router")]:
            codes.append(run(name, ["-m", f"src.{module}"]))
    run("guardrails", ["-m", "scripts.guardrail_demo"])
    codes.append(run("pytest", ["-m", "pytest", "-v", "-p", "no:cacheprovider"]))
    scan = subprocess.run([str(ROOT / "scripts/secret_scan.sh")], text=True, stdout=subprocess.PIPE)
    (EVIDENCE / "secret_scan.txt").write_text(scan.stdout, encoding="utf-8")
    codes.append(scan.returncode)
    summary = ROOT / "results/benchmark_summary.json"
    if (EVIDENCE / "task4.txt").read_text().rstrip().endswith("exit code: 0"):
        shutil.copy(summary, EVIDENCE / "benchmark_summary.json")
    else:
        (EVIDENCE / "benchmark_summary.json").unlink(missing_ok=True)
    (EVIDENCE / "meta.json").write_text(json.dumps(
        {"mode": mode, "date": datetime.date.today().isoformat(),
         "failed_steps": sum(c != 0 for c in codes)}), encoding="utf-8")
    return 1 if any(codes) else 0


if __name__ == "__main__":
    sys.exit(main())
