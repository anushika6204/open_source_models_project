#!/usr/bin/env bash
# Usage: scripts/check_grammar.sh /path/to/llama.cpp/build/bin/test-gbnf-validator
V="$1"; T=$(mktemp)
for s in '{"answer": "Tokyo", "confidence": 0.9}' '{"answer":"a \"q\"","confidence":1}' \
         'Sure! {"answer": "x", "confidence": 0.5}' '{"answer": "x", "confidence": 7}' \
         '{"answer": "", "confidence": 0.5}' '{"answer": "x"}'; do
  printf '%s' "$s" > "$T"
  printf 'INPUT: %s\n  -> ' "$s"; "$V" docs/answer.gbnf "$T" 2>&1 | head -1
done
rm -f "$T"
