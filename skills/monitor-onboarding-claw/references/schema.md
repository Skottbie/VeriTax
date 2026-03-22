# Monitor Onboarding Claw schema

## Input expectations

The harness owns snapshot completeness, normalization, and deterministic metric computation. The skill consumes the result.

Required top-level facts:

- `source_snapshot_id`
- `jurisdiction`
- `valuation_currency`
- `tax_constraints`
- compliance-baseline status
- complete `positions` list, in source order
- optional `realized_gains` or equivalent tax-materiality context

Each position should include identifying and economic facts such as:

- `symbol`
- `quantity`
- `cost_basis_unit`
- `current_price`
- `asset_sector`
- supplied constraint fields such as substitute blacklist or active cooldown

Each position should also include harness-computed metrics. Names may vary by harness, but the meaning should be explicit:

- `cost_exposure`
- `current_value`
- `portfolio_weight`
- `sector_concentration`
- `unrealized_pnl`
- `loss_pct`
- materiality/tax context if precomputed by the harness

Do not calculate these metrics in the skill. If the harness omits a metric needed for the monitoring decision, return invalid input.

## Invalid input shape

Use this shape only when a blocking harness fact is missing, ambiguous, or internally inconsistent. Do not produce partial candidates.

```json
{
  "status": "INVALID_INPUT",
  "source_snapshot_id": null,
  "errors": [
    {
      "code": "MISSING_FIELD",
      "field": "positions[0].metrics.unrealized_pnl",
      "message": "Harness did not provide unrealized PnL for this position."
    }
  ]
}
```

Set `source_snapshot_id` to its input string when available, otherwise `null`. Use one error item per blocking problem with `code` of `MISSING_FIELD`, `AMBIGUOUS_VALUE`, or `INCONSISTENT_VALUE`; include a precise `field` path and non-empty `message`.

## Candidate output shape

Return JSON only.

```json
{
  "status": "CANDIDATES",
  "jurisdiction": "AU",
  "valuation_currency": "AUD",
  "source_snapshot_id": "snapshot-2026-07-05-001",
  "positions_watch": [
    {
      "symbol": "ETH",
      "quantity": 2.5,
      "cost_basis_unit": 3200.0,
      "asset_sector": "L1",
      "tlh_threshold_pnl": -1200.0,
      "tlh_threshold_pct": -12.0,
      "substitute_blacklist": [
        "WETH"
      ],
      "wash_sale_cooldown_until": null,
      "monitoring_recommended": true,
      "reasoning": "Individualized explanation grounded in supplied facts and harness metrics."
    }
  ],
  "external_evidence": [],
  "evidence_conflicts": []
}
```

## `positions_watch` contract

Emit exactly one entry per input position, in source order. Include positions not recommended for persistence.

Required fields per entry:

- `symbol`
- `quantity`
- `cost_basis_unit`
- `asset_sector`
- `tlh_threshold_pnl`
- `tlh_threshold_pct`
- `substitute_blacklist`
- `wash_sale_cooldown_until`
- `monitoring_recommended`
- `reasoning`

When `monitoring_recommended` is `true`:

- at least one of `tlh_threshold_pnl` and `tlh_threshold_pct` must be present;
- every present threshold must be a finite negative number;
- a percentage threshold must be between `-50` and `-1`, inclusive;
- an absolute threshold must not exceed the harness-supplied maximum possible position loss if that limit is supplied.

When `monitoring_recommended` is `false`, both thresholds must be `null`.

## Runtime threshold semantics

The runtime monitor, not this skill, evaluates triggers. The intended semantics are:

```text
unrealized_pnl <= tlh_threshold_pnl OR loss_pct <= tlh_threshold_pct
```

The amount and percentage thresholds are independent gates. If one threshold is `null`, the runtime ignores that gate.

## External evidence schemas

```json
{
  "external_evidence": [
    {
      "evidence_id": "string",
      "kind": "string",
      "source": "string",
      "observed_at": "ISO-8601 timestamp",
      "summary": "string"
    }
  ],
  "evidence_conflicts": [
    {
      "evidence_ids": [
        "string"
      ],
      "issue": "string",
      "decision_impact": "string"
    }
  ]
}
```

