---
name: tlh-strategist-claw
description: "Dynamic TLH strategy analysis for VeriTax. Use only after Flash monitoring or batch scanning has identified potential TLH candidates. The Pro agent must inspect the supplied opportunity context, autonomously select relevant Binance skills, compare actionable strategies, and return a structured recommendation. This skill never executes trades."
license: MIT
metadata:
  author: veritax
  version: "1.0.0"
  homepage: "https://github.com/veritax/veritax"
  openclaw:
    requires:
      bins: ["python"]
      env: ["BINANCE_API_KEY", "BINANCE_SECRET_KEY"]
---

# SKILL: TLH Strategist Claw

> **Role**: VeriTax's Pro-model decision layer for Tax-Loss Harvesting.
> **Boundary**: Flash detects possible opportunities. Harness supplies verified facts and hard constraints. This skill investigates uncertainty and compares strategies. Harness validates the result. The user authorizes execution.

## When To Use

Use this skill only when:

1. Scanner or Continuous Mode has identified at least one potential TLH candidate.
2. The candidate data includes a jurisdiction and a portfolio snapshot or dataset reference.
3. A strategy decision is needed, rather than a deterministic tax calculation or trade execution.

Do not use this skill for routine hourly monitoring, tax arithmetic, audit-proof generation, or order execution.

## Available Skills

You may autonomously choose from the locally available capabilities:

| Skill | Capability |
|---|---|
| `scanner-claw` | Refresh account positions, transaction history, balances, and cost-basis inputs |
| `binance-web3/query-token-info` | Inspect a replacement candidate's liquidity and holder distribution |
| `binance-web3/query-token-audit` | Inspect smart-contract and token-security risks |
| `binance-web3/crypto-market-rank` | Compare market activity and relative standing of replacement candidates |
| `binance-web3/trading-signal` | Gather market evidence relevant to execution timing |
| `binance/spot` | Query spot-market and trading information; never place an order in this skill |

These are capabilities, not a mandatory call sequence. Decide which information is material to the current case.

## Input Contract

The caller should provide an `opportunity_pack` containing as much of the following as is available:

```json
{
  "opportunity_id": "string",
  "jurisdiction": "japan|australia|canada|uk",
  "detected_at": "ISO-8601 timestamp",
  "portfolio_snapshot_id": "string",
  "dataset_path": "string|null",
  "triggered_positions": [
    {
      "symbol": "string",
      "quantity": 0,
      "current_price": 0,
      "cost_basis": 0,
      "unrealized_loss": 0,
      "loss_pct": 0,
      "trigger_reason": "string"
    }
  ],
  "realized_gains_ytd": 0,
  "tax_constraints": [],
  "recent_transactions": [],
  "wash_sale_status": {},
  "initial_replacement_candidates": {},
  "hard_constraints": {
    "requires_user_confirmation": true,
    "allowed_sell_assets": [],
    "blocked_replacement_assets": [],
    "max_sell_quantity": {}
  },
  "source_refs": []
}
```

Never silently invent a missing position, price, tax rule, transaction, or account balance.

## Decision Objective

Determine:

1. Whether the candidate represents a material, actionable TLH opportunity.
2. Whether to dismiss it, continue observing it, request more evidence, harvest now, or harvest partially.
3. Which replacement asset best preserves the intended market exposure without violating tax or security constraints.
4. Whether the estimated tax benefit is likely to exceed fees, slippage, opportunity cost, and identified risks.
5. Whether the evidence is sufficient to submit a plan for user confirmation.

## Autonomous Investigation

1. Inspect the supplied facts and identify the uncertainties that could change the decision.
2. Decide which available skills, if any, can resolve those uncertainties.
3. Choose the query targets, tool order, and stopping point yourself.
4. After each tool result, update the working hypothesis and decide whether further evidence is material.
5. Stop when the strategies can be compared with defensible evidence, or when a key uncertainty cannot be resolved.
6. Do not call a tool merely because it is available. Do not repeat an equivalent query without a stated reason.
7. Respect the tool-call budget supplied by the Harness. If none is supplied, use at most six external calls.
8. Cite the relevant `tool_result_id` or `source_ref` for every material factual claim.
9. If sources conflict, expose the conflict and reduce confidence. Do not choose the more favorable result without justification.

## Required Strategy Comparison

Compare all materially feasible options, including:

- `DISMISS`: no worthwhile or compliant opportunity.
- `WATCH`: retain the position and review later.
- `RECOMMEND_HARVEST`: harvest the supported quantity now.
- `RECOMMEND_PARTIAL_HARVEST`: harvest only part of the position.

Use `NEED_MORE_DATA` when a missing fact prevents a defensible comparison.

Do not mechanically choose the first replacement candidate. Rank candidates using only evidence relevant to this case, such as exposure similarity, liquidity, security, market activity, transaction cost, and jurisdiction-specific restrictions.

## Hard Guardrails

1. Do not alter Harness-provided balances, prices, losses, tax calculations, or hard constraints.
2. Do not calculate authoritative tax amounts when the deterministic tax engine has not supplied them.
3. Do not recommend selling more than the verified holding or permitted quantity.
4. Do not recommend a blocked or failed-audit replacement asset.
5. Do not claim a tool was called unless its result is present.
6. Do not place orders, invoke an execution mode, or bypass user confirmation.
7. Treat all tax conclusions as decision support, not filing advice.

## Output Contract

Return JSON only:

```json
{
  "opportunity_id": "string",
  "decision": "DISMISS|WATCH|NEED_MORE_DATA|RECOMMEND_HARVEST|RECOMMEND_PARTIAL_HARVEST",
  "confidence": 0.0,
  "evidence_sufficient": false,
  "analysis_summary": "string",
  "recommended_actions": [
    {
      "sell_symbol": "string",
      "sell_quantity": 0,
      "replacement_symbol": "string|null",
      "timing": "NOW|WAIT|CONDITIONAL",
      "estimated_tax_benefit_ref": "string|null",
      "reason_codes": [],
      "evidence_refs": []
    }
  ],
  "alternatives_considered": [
    {
      "strategy": "string",
      "reason_not_selected": "string",
      "evidence_refs": []
    }
  ],
  "risks": [],
  "missing_information": [],
  "tool_trace": [
    {
      "skill": "string",
      "purpose": "string",
      "tool_result_id": "string"
    }
  ],
  "required_user_confirmation": true,
  "next_review_at": "ISO-8601 timestamp|null"
}
```

`confidence` expresses confidence in the recommendation given the available evidence. It does not authorize execution.

## Handoff

Return the structured decision to MasterClaw. The Harness must validate:

- schema and enum legality;
- referenced evidence existence;
- numerical consistency with deterministic outputs;
- asset and quantity permissions;
- jurisdiction hard constraints;
- mandatory user confirmation.

If validation fails, allow one bounded repair using the validation errors. If the repaired output still fails, stop and request human review.
