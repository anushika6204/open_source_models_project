"""Task 3: prompt-based tool calling with a strict parser and retry."""
from __future__ import annotations

import argparse
import ast
import json
import operator
import sys
from typing import Any, Callable

from .step01_config import Settings
from .step02_tracing import Tracer, setup_logging
from .step03_guardrails import (GuardrailError, StepLimitExceeded, ValidationFailed,
                                quarantine)
from .step04_llm_client import ChatClient, local_client
from .step05_validation import parse_strict

_OPS: dict[type, Callable[..., float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.USub: operator.neg}


def calculator(expression: str) -> str:
    """Arithmetic only, evaluated by walking the syntax tree (no eval)."""
    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.operand))
        raise ValueError("unsupported expression")

    if len(expression) > 100:
        raise ValueError("expression too long")
    return str(walk(ast.parse(expression, mode="eval").body))


def word_count(text: str) -> str:
    return str(len(text.split()))


# name -> (function, name of its single string argument)
TOOLS: dict[str, tuple[Callable[[str], str], str]] = {
    "calculator": (calculator, "expression"),
    "word_count": (word_count, "text"),
}

SYSTEM = (
    'Reply with ONE JSON object only: {"action": "calculator|word_count|final", '
    '"args": {}, "answer": ""}. calculator args: {"expression": "2+3*4"}. '
    'word_count args: {"text": "..."}. After a TOOL_RESULT, use action "final" with the '
    'answer in "answer" and empty args.')

TURN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"action": {"enum": [*TOOLS, "final"]},
                   "args": {"type": "object"}, "answer": {"type": "string"}},
    "required": ["action", "args", "answer"],
    "additionalProperties": False,
}


def parse_turn(raw: str) -> dict[str, Any]:
    turn = parse_strict(raw, TURN_SCHEMA)
    if turn["action"] == "final":
        if turn["args"] or not turn["answer"].strip():
            raise ValidationFailed("final needs empty args and a non-empty answer")
        return turn
    key = TOOLS[turn["action"]][1]
    if set(turn["args"]) != {key} or not isinstance(turn["args"][key], str):
        raise ValidationFailed(f"{turn['action']} needs exactly one string argument {key!r}")
    return turn


def run_agent(goal: str, client: ChatClient) -> str:
    """Loop model -> parse -> tool. Bad turns and tool errors are fed back and count as steps."""
    cfg, tracer = client.settings, client.tracer
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": goal}]
    for step in range(1, cfg.max_steps + 1):
        raw = client.complete(messages).text
        try:
            turn = parse_turn(raw)
        except ValidationFailed as exc:
            quarantine(raw, str(exc), tracer)
            feedback = f"INVALID REPLY: {exc}. Follow the protocol."
        else:
            if turn["action"] == "final":
                tracer.record("final", step=step, answer=turn["answer"])
                return turn["answer"]
            func, key = TOOLS[turn["action"]]
            try:
                output = func(turn["args"][key])
                feedback = f"TOOL_RESULT: {output}"
                tracer.record("tool_call", tool=turn["action"], args=turn["args"], output=output)
            except (ValueError, SyntaxError, ArithmeticError, RecursionError) as exc:
                feedback = f"TOOL_ERROR: {exc}"
                tracer.record("tool_error", tool=turn["action"], error=str(exc))
        messages += [{"role": "assistant", "content": raw[:500]},
                     {"role": "user", "content": feedback}]
    tracer.record("step_limit_reached", limit=cfg.max_steps)
    raise StepLimitExceeded(f"step limit of {cfg.max_steps} reached")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("goal", nargs="?", default="What is 23 * 19 + 4?")
    args = parser.parse_args()
    setup_logging()
    settings = Settings()
    tracer = Tracer("task3-tools", settings.trace_dir)
    try:
        answer = run_agent(args.goal, local_client(settings, tracer))
    except GuardrailError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"ANSWER: {answer}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
