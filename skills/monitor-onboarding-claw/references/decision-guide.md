# TLH monitoring decision guide

Use this guide to choose whether each position deserves continuous TLH monitoring and, if so, the strategy parameters.

## Recommend monitoring when

Monitoring is usually worthwhile when several of these are true:

- harness metrics show an existing unrealized loss or realistic near-term path to a harvestable loss;
- position exposure is material relative to portfolio size or realized-gain context;
- the asset is volatile enough that continuous monitoring could catch a useful loss window;
- jurisdiction and supplied constraints allow the loss to matter;
- substitutes are available or constraints are manageable;
- monitoring will not create mostly noise, dust alerts, or impossible actions.

## Do not recommend monitoring when

Set `monitoring_recommended: false` when the supplied facts make continuous TLH monitoring low-value, inapplicable, or operationally useless. Common cases:

- TLH is not applicable under the supplied jurisdiction or tax constraints;
- exposure is too small to justify continuous checks;
- current and plausible near-term loss is immaterial against supplied tax context;
- stablecoin or cash-like exposure has negligible useful loss potential;
- active cooldown, substitute restrictions, or account constraints make action unavailable;
- harness metrics are missing or ambiguous enough that no reliable strategy can be chosen.

## Threshold selection

Choose thresholds from supplied facts and harness metrics, not from recomputation.

- Use an absolute PnL gate for tax materiality: the loss amount should be worth action costs and bookkeeping friction.
- Use a percentage gate for relative drawdown: it catches meaningful losses in positions whose absolute size or volatility makes a percentage trigger more informative.
- Use both gates when either kind of loss signal could independently matter.
- Use one gate when the other would be noisy, redundant, or unsupported by harness metrics.
- Keep thresholds negative. Do not set thresholds for positions not recommended for monitoring.

## Reasoning requirements

Each `reasoning` string should state:

1. the position-specific facts and harness metrics that drove the decision;
2. the jurisdiction or tax-constraint relevance;
3. why monitoring is or is not worth continuous checks;
4. why each selected threshold is appropriate, when thresholds are present.

Do not use generic portfolio-wide boilerplate as the whole explanation. If two positions receive the same decision, still explain each one using its own facts.

## External evidence

External research is optional. Use it only when current volatility, market structure, or asset-specific facts could change a decision or threshold. Prefer no external calls when the harness metrics and supplied constraints are already decision-sufficient.

