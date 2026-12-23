"""Task 4: latency, tokens/sec, quality and cost, local vs hosted, on 20 prompts."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .step01_config import Settings
from .step02_tracing import Tracer, setup_logging
from .step03_guardrails import GuardrailError
from .step04_llm_client import ChatClient, hosted_client, local_client

PROMPTS = Path(__file__).resolve().parent.parent / "data" / "prompts.json"


@dataclass
class Row:
    target: str
    model: str
    prompt_id: int
    ok: bool
    passed: bool
    latency_s: float = 0.0
    completion_tokens: int = 0
    tokens_per_s: float = 0.0
    cost_usd: float = 0.0
    error: str = ""


def grade(output: str, pattern: str) -> bool:
    """Quality check: the expected regex appears in the answer."""
    return re.search(pattern, output, re.IGNORECASE) is not None


def cost_usd(target: str, prompt_tokens: int, completion_tokens: int, latency_s: float) -> float:
    """Hosted: per-token prices. Local: machine cost per hour (0 if not set)."""
    if target == "hosted":
        in_price = float(os.environ.get("HOSTED_USD_PER_M_INPUT", "0.15"))
        out_price = float(os.environ.get("HOSTED_USD_PER_M_OUTPUT", "0.60"))
        return (prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000
    return latency_s / 3600 * float(os.environ.get("LOCAL_USD_PER_HOUR", "0"))


def run_target(target: str, client: ChatClient, prompts: list[dict[str, Any]]) -> list[Row]:
    rows: list[Row] = []
    for item in prompts:
        try:
            res = client.complete([{"role": "user", "content": item["prompt"]}])
        except GuardrailError as exc:
            rows.append(Row(target, client.model, item["id"], False, False, error=str(exc)))
            continue
        rows.append(Row(
            target, client.model, item["id"], True, grade(res.text, item["expect"]),
            round(res.latency_s, 4), res.completion_tokens,
            # End-to-end rate: includes queueing and prompt processing time.
            round(res.completion_tokens / res.latency_s, 2) if res.latency_s else 0.0,
            cost_usd(target, res.prompt_tokens, res.completion_tokens, res.latency_s)))
    return rows


def summarise(rows: list[Row]) -> list[dict[str, Any]]:
    out = []
    for target in dict.fromkeys(r.target for r in rows):
        group = [r for r in rows if r.target == target]
        done = [r for r in group if r.ok]
        lat = sorted(r.latency_s for r in done)
        out.append({
            "target": target, "model": group[0].model, "prompts": len(group),
            "errors": len(group) - len(done),
            "quality_pass_rate": round(sum(r.passed for r in group) / len(group), 3),
            "median_latency_s": round(statistics.median(lat), 3) if lat else None,
            "p95_latency_s": round(lat[max(0, -(-95 * len(lat) // 100) - 1)], 3) if lat else None,
            "mean_tokens_per_s": round(statistics.mean(r.tokens_per_s for r in done), 1) if done else None,
            "total_cost_usd": round(sum(r.cost_usd for r in group), 6)})
    return out


def save(rows: list[Row], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "benchmark_rows.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(asdict(rows[0])))
        writer.writeheader()
        writer.writerows(asdict(r) for r in rows)
    (out_dir / "benchmark_summary.json").write_text(
        json.dumps(summarise(rows), indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=["local", "hosted"],
                        default=["local", "hosted"])
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    setup_logging()
    settings = Settings()
    tracer = Tracer("task4-benchmark", settings.trace_dir)
    prompts = json.loads(PROMPTS.read_text(encoding="utf-8"))
    rows: list[Row] = []
    factories = {"local": local_client, "hosted": hosted_client}
    for target in args.targets:
        try:
            client = factories[target](settings, tracer)
        except GuardrailError as exc:
            print(f"SKIPPED {target}: {exc}", file=sys.stderr)
            continue
        rows += run_target(target, client, prompts)
    if not rows:
        return 1
    save(rows, args.out)
    print(json.dumps(summarise(rows), indent=2))
    return 0 if any(r.ok for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
