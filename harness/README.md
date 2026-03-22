# VeriTax TLH Harness Prototype

This directory contains a minimal LangGraph prototype for one real-mode TLH
opportunity lifecycle. It does not replace the existing demo workflow.

## What It Controls

The graph owns:

1. Opportunity-pack construction
2. Pro-strategy invocation
3. Deterministic strategy validation
4. At most one repair attempt
5. Human approval through a LangGraph interrupt
6. Pre-execution revalidation
7. Dry-run execution
8. Audit-record persistence

The model may propose a strategy, but it cannot choose the next workflow state,
change verified balances, bypass validation, approve itself, or expand the
execution scope after approval.

## Run

```powershell
.\.venv\Scripts\python.exe -m pip install -r harness\requirements.txt

# Approve and complete a dry-run
.\.venv\Scripts\python.exe -m harness.demo --decision approve

# Reject at the human approval gate
.\.venv\Scripts\python.exe -m harness.demo --opportunity-id tlh-demo-002 --decision reject

# Stop at the persisted interrupt
.\.venv\Scripts\python.exe -m harness.demo --opportunity-id tlh-demo-003 --decision pause

# Resume the same opportunity in a later process
.\.venv\Scripts\python.exe -m harness.demo --opportunity-id tlh-demo-003 --decision approve --resume-existing
```

Checkpoints are stored in `harness/tlh_harness.sqlite`. Each
`opportunity_id` is used as the LangGraph `thread_id`.

## Current Boundary

- `MockStrategistAdapter` stands in for the Pro model and
  `tlh-strategist-claw`.
- `MockExecutionAdapter` only supports dry-run execution.
- The graph does not call Binance or OpenClaw in this prototype.
- SQLite is suitable for this local prototype, not the final production
  deployment.
