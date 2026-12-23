# Open Source Models in Code

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen2.5:7b-instruct        # Ollama serves http://localhost:11434/v1
export OPENAI_API_KEY=...              # hosted model; never write it into a file
```
Windows PowerShell: `.venv\Scripts\Activate.ps1` and `$env:OPENAI_API_KEY="..."`.

## Run each task
| Task | Command |
|---|---|
| 1 Local serving | `python -m src.step06_local_serving "your prompt"` |
| 2 Grammar JSON | `python -m src.step07_grammar_json "your question"` |
| 3 Tool shim | `python -m src.step08_tool_shim "What is 23*19+4?"` |
| 4 Benchmark | `python -m src.step09_benchmark` |
| 5 Fallback router | `python -m src.step10_fallback_router "What is 7*8?"` |
| Tests | `python -m pytest -v` |

### Task 2 needs a grammar-capable server
```bash
llama-server -m <qwen2.5-7b-instruct.gguf> --port 8080
export LOCAL_BASE_URL=http://localhost:8080/v1 GRAMMAR_BACKEND=llamacpp
```
For vLLM set `GRAMMAR_BACKEND=vllm`, `LOCAL_BASE_URL`, and `LOCAL_MODEL`.

## Evidence and report
```bash
python scripts/collect_evidence.py --mode live   # real models (use stub to test the pipeline)
python scripts/generate_report.py
```
The evidence in this copy is **stub mode**: replies are scripted, not from a model.
Run live mode before submitting.

## Reflection (draft: rewrite after your live runs, in your own words)
The main design choice was to send every model call through one client. Each task needs the same
protections, and putting timeout, retry, budget and tracing in one place meant they could be tested
once over real HTTP against a stub server. Turning off the SDK's own retries mattered, because
hidden retries would not appear in the traces.

"JSON mode" and grammar-constrained decoding are not the same thing. A prompt only asks for JSON,
while a grammar removes illegal tokens as the model generates. Ollama's OpenAI endpoint does not
accept a custom grammar, so the grammar path targets llama.cpp or vLLM. Validation stays in place
even then, since a reply can be cut off at the token limit, and valid JSON can still be wrong.

The tool shim showed why a parser should be strict. Accepting prose or code fences looks helpful,
but it hides protocol failures. Rejecting them and sending the reason back gives the model a
bounded chance to repair its reply.

The weakest part is the fallback signal. Self-reported confidence is easy to read but poorly
calibrated, so a confident wrong answer passes. A better version would compare it with log
probabilities or agreement across repeated samples, and measure which predicts errors.

Still to add from live runs: which prompts the local model failed, how its latency compared with
the hosted model, and how often the router fell back.

## Test output
See `evidence/pytest.txt`; it is also pasted below.
```
$ python -m pytest -v -p no:cacheprovider
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /usr/bin/python3
rootdir: /home/claude/osm
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.13.0, anyio-4.16.0
collecting ... collected 25 items

tests/test_guardrails.py::test_retry_then_success PASSED                 [  4%]
tests/test_guardrails.py::test_timeout_fires PASSED                      [  8%]
tests/test_guardrails.py::test_client_error_is_not_retried PASSED        [ 12%]
tests/test_step06_local_serving.py::test_success PASSED                  [ 16%]
tests/test_step06_local_serving.py::test_server_down_fails_gracefully PASSED [ 20%]
tests/test_step07_grammar_json.py::test_success_sends_grammar_and_no_response_format PASSED [ 24%]
tests/test_step07_grammar_json.py::test_invalid_output_hits_step_limit[not json] PASSED [ 28%]
tests/test_step07_grammar_json.py::test_invalid_output_hits_step_limit[```json\n{"answer": "Tokyo", "confidence": 0.9}\n```] PASSED [ 32%]
tests/test_step07_grammar_json.py::test_invalid_output_hits_step_limit[{"answer": "x", "confidence": 7}] PASSED [ 36%]
tests/test_step07_grammar_json.py::test_invalid_output_hits_step_limit[{"answer": "x", "confidence": NaN}] PASSED [ 40%]
tests/test_step08_tool_shim.py::test_success_with_retry PASSED           [ 44%]
tests/test_step08_tool_shim.py::test_unknown_tool_is_never_run PASSED    [ 48%]
tests/test_step08_tool_shim.py::test_wrong_args_rejected PASSED          [ 52%]
tests/test_step08_tool_shim.py::test_calculator_rejects_unsafe_input[__import__('os')] PASSED [ 56%]
tests/test_step08_tool_shim.py::test_calculator_rejects_unsafe_input[2**999999] PASSED [ 60%]
tests/test_step08_tool_shim.py::test_calculator_rejects_unsafe_input[a+1] PASSED [ 64%]
tests/test_step09_benchmark.py::test_success PASSED                      [ 68%]
tests/test_step09_benchmark.py::test_failure_is_recorded_not_raised PASSED [ 72%]
tests/test_step09_benchmark.py::test_there_are_20_prompts PASSED         [ 76%]
tests/test_step10_fallback_router.py::test_confident_local_answer_is_kept PASSED [ 80%]
tests/test_step10_fallback_router.py::test_falls_back[{"answer": "54", "confidence": 0.2}] PASSED [ 84%]
tests/test_step10_fallback_router.py::test_falls_back[garbage] PASSED    [ 88%]
tests/test_step10_fallback_router.py::test_falls_back[500] PASSED        [ 92%]
tests/test_step10_fallback_router.py::test_both_fail PASSED              [ 96%]
tests/test_step10_fallback_router.py::test_over_budget_is_not_sent_anywhere PASSED [100%]

============================= 25 passed in 12.01s ==============================
exit code: 0
```
