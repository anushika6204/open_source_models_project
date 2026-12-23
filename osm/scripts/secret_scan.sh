#!/usr/bin/env bash
# Look for hard-coded keys in the whole project. A match is a failure.
cd "$(dirname "$0")/.."
PATTERN='sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|gh[pousr]_[A-Za-z0-9]{36}'
echo "\$ grep -rInE '$PATTERN' ."
if grep -rInE "$PATTERN" . --exclude-dir=.git --exclude-dir=.venv; then
  echo "FAIL: possible secret found"; exit 1
fi
echo "PASS: no matches"
echo "\$ grep -rn OPENAI_API_KEY src"
grep -rn --include='*.py' OPENAI_API_KEY src
