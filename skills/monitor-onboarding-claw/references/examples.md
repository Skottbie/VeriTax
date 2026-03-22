# Monitor Onboarding Claw examples

## Candidate example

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
      "reasoning": "ETH has a harness-reported 8000 AUD cost exposure, 7000 AUD current value, -1000 AUD unrealized PnL, -12.5% loss, and high L1 sector concentration. Continuous monitoring is worthwhile because the supplied AU constraints allow capital losses to offset capital gains and the position is material enough for a harvest window to matter. The -1200 AUD gate captures absolute tax materiality; the independent -12% gate captures relative drawdown in a concentrated volatile asset."
    },
    {
      "symbol": "USDT",
      "quantity": 5000.0,
      "cost_basis_unit": 1.0,
      "asset_sector": "Stablecoin",
      "tlh_threshold_pnl": null,
      "tlh_threshold_pct": null,
      "substitute_blacklist": [],
      "wash_sale_cooldown_until": null,
      "monitoring_recommended": false,
      "reasoning": "USDT has a harness-reported 5000 AUD cost exposure and no current unrealized loss. As stablecoin exposure with negligible useful loss volatility under the supplied AU constraints, it does not justify continuous TLH monitoring."
    }
  ],
  "external_evidence": [],
  "evidence_conflicts": []
}
```

## Singapore non-applicability example

```json
{
  "status": "CANDIDATES",
  "jurisdiction": "SG",
  "valuation_currency": "SGD",
  "source_snapshot_id": "snapshot-sg-001",
  "positions_watch": [
    {
      "symbol": "BTC",
      "quantity": 0.25,
      "cost_basis_unit": 90000.0,
      "asset_sector": "StoreOfValue",
      "tlh_threshold_pnl": null,
      "tlh_threshold_pct": null,
      "substitute_blacklist": [],
      "wash_sale_cooldown_until": null,
      "monitoring_recommended": false,
      "reasoning": "The supplied jurisdiction is Singapore and the supplied constraints do not identify applicable capital-gains TLH treatment, so continuous TLH monitoring is not recommended for this position regardless of its harness-reported loss metrics."
    }
  ],
  "external_evidence": [],
  "evidence_conflicts": []
}
```

## Invalid input example

```json
{
  "status": "INVALID_INPUT",
  "source_snapshot_id": "snapshot-2026-07-05-001",
  "errors": [
    {
      "code": "MISSING_FIELD",
      "field": "positions[2].metrics.loss_pct",
      "message": "Harness did not provide loss percentage, so the skill cannot choose a percentage gate without recomputing deterministic metrics."
    }
  ]
}
```
