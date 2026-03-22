---
name: monitor-onboarding-claw
description: "Use when a baseline-qualified portfolio snapshot already has harness-computed TLH metrics and Codex must decide which positions deserve continuous TLH monitoring, choose position-specific monitoring strategy parameters, and provide individualized reasoning before monitoring starts."
---

# Monitor Onboarding Claw

## Purpose

Convert one complete, baseline-qualified portfolio snapshot plus harness-computed metrics into TLH monitoring recommendations. The skill decides strategy; it does not calculate deterministic metrics or operate the monitor.

## Read only as needed

- Detailed input/output schema: [references/schema.md](references/schema.md)
- Decision heuristics and parameter guidance: [references/decision-guide.md](references/decision-guide.md)
- JSON examples: [references/examples.md](references/examples.md)

## Required context from the harness

Use this skill only after the harness provides:

- a complete portfolio snapshot and `source_snapshot_id`;
- jurisdiction, valuation currency, tax constraints, and compliance-baseline status;
- one entry per position, in source order;
- precomputed per-position metrics such as cost exposure, current value, portfolio weight, sector concentration, unrealized PnL, loss percentage, and any realized-gain context.

Treat all deterministic metrics as harness-owned facts. Do not recompute, normalize, repair, or infer them.

## Responsibilities

For every input position:

1. Decide whether continuous TLH monitoring is worthwhile.
2. Choose monitoring strategy parameters, including TLH loss gates when monitoring is recommended.
3. Explain the decision with individualized reasoning grounded in supplied position facts, precomputed metrics, jurisdiction, constraints, and relevant risk context.
4. Preserve one-to-one coverage: emit exactly one `positions_watch` entry per input position, in source order.

## Non-responsibilities

Do not:

- compute deterministic metrics such as cost exposure, current value, portfolio weight, sector concentration, unrealized PnL, or loss percentage;
- validate your own output or act as the independent validation layer;
- write `monitor_config`;
- start cron or continuous monitoring;
- execute trades or authorize TLH actions;
- calculate authoritative tax liability, filing amounts, or the compliance baseline.

If a required harness fact is absent or ambiguous, do not invent it. Return the invalid-input shape from [references/schema.md](references/schema.md) instead of producing partial candidates.

## Decision workflow

1. Confirm the harness says the first full scan and compliance baseline are complete and continuous monitoring has not already started for this snapshot.
2. Apply jurisdiction and tax-constraint applicability first.
3. Use the harness metrics to classify each position's TLH monitoring value, materiality, concentration relevance, cooldown/substitute constraints, and risk of useless noise.
4. Select position-specific thresholds and monitoring parameters only for positions where `monitoring_recommended` is `true`.
5. Produce JSON only, following the contract in [references/schema.md](references/schema.md).

## Applicability gate

If `jurisdiction` is Singapore (`SG` or `Singapore`) or `tax_constraints` explicitly says TLH is not applicable, set every position to:

- `monitoring_recommended: false`
- `tlh_threshold_pnl: null`
- `tlh_threshold_pct: null`

Explain the supplied non-applicability fact in each position's `reasoning`. Do not recast Singapore trading-income treatment or a trading-business exception as capital-gains TLH.

## Position guidance

- Make a genuine Boolean decision in `monitoring_recommended`.
- Recommend monitoring only when the position has enough loss-harvesting value, tax relevance, and operational usefulness to justify continuous TLH checks.
- Individualize thresholds; identical values are acceptable only when each is independently supported by that position's supplied facts and harness metrics.
- When both absolute and percentage gates are present, explain why each gate exists. They are independent OR-triggered protections, not two representations of the same loss point.
- When `monitoring_recommended` is `false`, both thresholds must be `null` and `reasoning` must say why continuous monitoring is not worth it.
- Set `substitute_blacklist` and `wash_sale_cooldown_until` from supplied constraints only.

## External investigation

External calls are optional. Use them only for evidence that could change a monitoring decision or threshold, such as decision-relevant volatility or market structure. Keep calls minimal and record only evidence that actually returned. Preserve material source conflicts in `evidence_conflicts`.

## Output contract

Return JSON only, with no Markdown fence or surrounding prose. The top-level result must contain `positions_watch`, and every entry must include `monitoring_recommended` and non-empty `reasoning`.

See [references/schema.md](references/schema.md) for the full schema and [references/examples.md](references/examples.md) for examples.

