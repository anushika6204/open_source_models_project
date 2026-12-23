"""Build docs/Project_Report.pdf from the files in evidence/."""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.platypus import (PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"
STYLES = getSampleStyleSheet()
CODE = STYLES["Code"].clone("small", fontSize=7, leading=8.5, leftIndent=0)
NAVY = colors.HexColor("#1f3a5f")


def P(text: str, style: str = "BodyText") -> Paragraph:
    return Paragraph(text, STYLES[style])


def table(rows: list[list[str]], widths: list[float]) -> Table:
    cells = [[P(escape(str(c))) for c in r] for r in rows]
    t = Table(cells, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce6f2")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def log(name: str, keep: tuple[str, ...] = (), limit: int = 30) -> Preformatted:
    """Excerpt of an evidence file; long lines are cut, full text stays in evidence/."""
    path = EV / f"{name}.txt"
    if not path.exists():
        return Preformatted("(not collected)", CODE)
    lines = path.read_text(encoding="utf-8").splitlines()
    if keep:
        lines = [x for x in lines if any(k in x for k in keep)]
    if len(lines) > limit:
        lines = lines[:limit // 2] + ["..."] + lines[-(limit // 2):]
    out = []
    for line in lines:
        out += textwrap.wrap(line[:220], 108, subsequent_indent="    ") or [""]
    return Preformatted("\n".join(out).encode("latin-1", "replace").decode("latin-1"), CODE)


def diagram() -> Drawing:
    d = Drawing(480, 210)

    def box(x: int, y: int, w: int, text: str) -> None:
        d.add(Rect(x, y, w, 30, rx=4, ry=4, fillColor=colors.HexColor("#dce6f2"), strokeColor=NAVY))
        d.add(String(x + w / 2, y + 11, text, textAnchor="middle", fontSize=8))

    def arrow(x1: int, y1: int, x2: int, y2: int) -> None:
        d.add(Line(x1, y1, x2, y2, strokeColor=NAVY))
        d.add(Polygon([x2, y2, x2 - 3, y2 + 6, x2 + 3, y2 + 6], fillColor=NAVY, strokeColor=NAVY))

    box(150, 175, 180, "Task entry points (steps 06-10)")
    box(150, 118, 180, "Validation (05) and guardrails (03)")
    box(150, 61, 180, "ChatClient (04)")
    box(30, 4, 170, "Local server (Ollama / vLLM / llama.cpp)")
    box(280, 4, 170, "Hosted model (fallback, benchmark)")
    box(370, 118, 105, "Traces (02)")
    arrow(240, 175, 240, 148)
    arrow(240, 118, 240, 91)
    arrow(205, 61, 115, 34)
    arrow(275, 61, 365, 34)
    d.add(Line(330, 133, 370, 133, strokeColor=NAVY, strokeDashArray=[3, 2]))
    return d


def footer(canvas, doc) -> None:
    canvas.setFont("Helvetica", 8)
    canvas.drawString(18 * mm, 10 * mm, "Open Source Models - Project Report")
    canvas.drawRightString(192 * mm, 10 * mm, f"Page {doc.page}")


def main() -> None:
    meta = json.loads((EV / "meta.json").read_text())
    live = meta["mode"] == "live"
    status = (f"Evidence mode: LIVE, collected {meta['date']}. Failed steps: {meta['failed_steps']}."
              if live else
              f"Evidence mode: STUB, collected {meta['date']}. Model replies come from a scripted test "
              "server. They show that the code paths work. They are NOT model results, and the live "
              "benchmark and live serving evidence are still outstanding.")
    s = [P("Implement Open Source Models in Code", "Title"),
         P("Local inference, grammar-constrained JSON, tool shim, benchmark, fallback router", "Heading3"),
         table([["Status"], [status]], [174]), Spacer(1, 8),
         P("1. Scope", "Heading1"),
         P("A small Python package that talks to any OpenAI-compatible server. All tasks share one "
           "guarded client, so timeouts, retries, token budget and tracing behave the same way."),
         P("2. Architecture", "Heading1"), diagram(), Spacer(1, 8),
         table([["File", "Responsibility"],
                ["step01_config", "Settings read from environment variables"],
                ["step02_tracing", "One JSON trace file per run"],
                ["step03_guardrails", "Budget, retry, limits, quarantine"],
                ["step04_llm_client", "Single model-call path"],
                ["step05_validation", "Strict JSON and schema checks"],
                ["step06 to step10", "Tasks 1 to 5"]], [45, 129]),
         PageBreak(), P("3. Tasks and evidence", "Heading1")]
    tasks = [
        ("Task 1: Local serving", "task1", "python -m src.step06_local_serving",
         "OpenAI SDK pointed at a local base URL. Empty prompts and empty replies are rejected.",
         "Success; server down after three logged attempts."),
        ("Task 2: Grammar-constrained JSON", "task2", "python -m src.step07_grammar_json",
         "A GBNF grammar is sent to llama.cpp or vLLM; response_format is not used. The reply is "
         "still validated. With Ollama (backend none) the method is prompt and repair only.",
         "Grammar is sent; four kinds of bad output reach the step limit."),
        ("Task 3: Tool calling shim", "task3", "python -m src.step08_tool_shim",
         "A JSON protocol in the system prompt, strict parser, per-tool argument checks, feedback "
         "retry. The calculator walks the syntax tree and never calls eval.",
         "Retry then success; unknown tool, wrong arguments and unsafe expressions rejected."),
        ("Task 4: Benchmark", "task4", "python -m src.step09_benchmark",
         "20 prompts with regex quality checks. Records latency, end-to-end tokens/sec, pass rate "
         "and cost.", "Summary and files written; an unreachable target is recorded as errors."),
        ("Task 5: Fallback router", "task5", "python -m src.step10_fallback_router",
         "Local first. Hosted is used on invalid output, unavailability or low self-reported "
         "confidence. Over-budget requests are sent nowhere.",
         "Accepted locally; three fallback causes; both fail; over budget."),
    ]
    for title, name, command, how, tested in tasks:
        s += [P(title, "Heading2"), P(escape(how)), P(f"<b>Run:</b> {command}"),
              P(f"<b>Tests:</b> {tested}")]
        if name != "task4":
            s.append(log(name, limit=14))
    s.append(P("Grammar check with llama.cpp's validator (independent of any model)", "Heading3"))
    s.append(log("grammar_validator"))
    s.append(P("4. Benchmark results", "Heading1"))
    summary = EV / "benchmark_summary.json"
    if not live:
        s.append(P("<b>Pending.</b> No real model has been run, so there are no latency, speed, "
                   "quality or cost figures to report. Run the collector with --mode live."))
    elif summary.exists():
        data = json.loads(summary.read_text())
        keys = ["model", "prompts", "errors", "quality_pass_rate", "median_latency_s",
                "p95_latency_s", "mean_tokens_per_s", "total_cost_usd"]
        s.append(table([["Metric", *[d["target"] for d in data]]] +
                       [[k, *[d[k] for d in data]] for k in keys], [60] + [57] * len(data)))
        s.append(P("Hosted prices are configurable assumptions; check the current price list. Local "
                   "cost is zero unless LOCAL_USD_PER_HOUR is set."))
    else:
        s.append(P("The benchmark run failed. See evidence/task4.txt."))
        s.append(log("task4"))
    s += [P("5. Guardrails", "Heading1"),
          P("Triggered on purpose against a stub server (fault injection)."),
          log("guardrails", ("===", "step_limit", "Timeout", "retry_backoff", "transient",
                             "budget", "quarantined", "REFUSED", "RESULT"), 60),
          P("Secret hygiene", "Heading2"), log("secret_scan"),
          P("6. Test results", "Heading1"), log("pytest", ("PASSED", "FAILED", "passed", "failed"), 60),
          P("7. Limitations", "Heading1")]
    for item in [
        "Token budget uses a character-based estimate, not the model's tokenizer.",
        "Self-reported confidence is poorly calibrated; a confident wrong answer is not caught.",
        "Regex grading is a rough quality measure, and 20 prompts is a small sample.",
        "Tokens/sec is end to end, so it includes prompt processing.",
        "Timeout is applied by the HTTP client per network operation, not as a whole-run deadline.",
        "The grammar was checked with the llama.cpp validator, not against a running server. The "
        "vLLM request field depends on the vLLM version.",
        "The stretch task is not implemented: the Topic 1 agent loop was not supplied."]:
        s.append(P("- " + item))
    SimpleDocTemplate(str(ROOT / "docs/Project_Report.pdf"), pagesize=A4, leftMargin=18 * mm,
                      rightMargin=18 * mm, title="Open Source Models - Project Report").build(
        s, onFirstPage=footer, onLaterPages=footer)
    print("wrote docs/Project_Report.pdf")


if __name__ == "__main__":
    main()
