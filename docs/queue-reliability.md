# Stage 1 Queue Reliability

The execution queue is an integration boundary, not the mission-authority or source of truth.

## Delivery semantics

- PostgreSQL stores submission state before queue publication.
- Delivery uses at-least-once semantics.
- Workers must acknowledge only after the execution result is durably recorded.
- Every delivery includes a submission ID and execution ID.
- Processing must be idempotent with database uniqueness constraints.

## Worker crashes

- Execution leases expire if the worker disappears.
- An interrupted sandbox execution is requeued or marked timed out after lease expiry.
- Work is retried only a bounded number of times.
- Permanent dead-letter records retain the submission and failure category.

## Duplicate delivery

- Reprocessing the same execution ID returns the existing result.
- A submission cannot produce duplicate mission completion or XP.
- Mission closure and XP issuance are performed by a separate FastAPI transaction.

## Retries

- Retry transient queue, E2B connection and temporary sandbox failures.
- Do not retry permanent source validation or unsupported-environment failures.
- Retry attempts use bounded exponential backoff.
- Retry metadata is recorded without raw learner code.

## E2B outages

- Submission remains `queued` or `temporarily_unavailable`.
- A circuit breaker prevents an outage from flooding E2B.
- Learners receive a retryable service message rather than a false mission failure.
- Recovered submissions resume without re-awarding rewards.

## Security and observability

- Queue payloads contain identifiers and source references, not secrets.
- Logs exclude source code and full LLM prompts.
- Correlation IDs connect submission, worker, execution and audit records.
