# Architecture

## Components

```mermaid
flowchart TD
  T[Tasks: steps 06-10] --> V[step05 validation]
  T --> C[step04 ChatClient]
  C --> G[step03 budget and retry]
  C --> L[Local server: Ollama / vLLM / llama.cpp]
  C --> H[Hosted model]
  C --> R[step02 traces]
  V --> Q[traces/quarantine]
  CFG[step01 config from env] --> C
```

Dependencies point one way: a step imports only lower-numbered steps.

## Request flow (Task 5)

```mermaid
sequenceDiagram
  participant U as Caller
  participant R as Router
  participant L as Local
  participant H as Hosted
  U->>R: question
  R->>L: prompt + grammar (if backend supports it)
  L-->>R: text
  R->>R: strict parse, schema, confidence
  alt valid and confident
    R-->>U: local answer
  else invalid, unsure or unavailable
    R->>H: prompt
    H-->>R: text
    R->>R: strict parse and schema
    R-->>U: hosted answer or controlled error
  end
```

## Guardrails

| Control | Where | Default | Setting |
|---|---|---|---|
| Step limit (JSON repair, tool loop) | steps 07, 08 | 5 | MAX_STEPS |
| Timeout | step04 | 60 s | TIMEOUT_S |
| Retry, exponential backoff | step03 | 3 attempts, 1 s base | MAX_ATTEMPTS, BACKOFF_S |
| Token budget (estimated) | step03 | 2000 | TOKEN_BUDGET |
| Validation and quarantine | steps 05-08 | always | - |
| Keys from environment only | step01 | - | OPENAI_API_KEY |

## Design decisions

- **One client path.** SDK retries are off so every retry is ours and appears in the trace.
- **Transient errors only** are retried: timeout, connection, 429, 5xx. A 401 fails at once.
- **Grammar by backend.** llama.cpp takes `grammar`; vLLM takes `structured_outputs.grammar`
  (check your version). Ollama's OpenAI endpoint gets no grammar, so use llama.cpp or vLLM for Task 2.
- **Validate even with a grammar**, because output can be cut off by the token limit.
- **Invalid output is quarantined**, never returned.
- **Over-budget requests** are not forwarded to the hosted model.

## Known limits

Traces store full prompts and replies, so do not send personal data. Quarantined text is kept
on disk. There is no whole-run deadline and no concurrency.
