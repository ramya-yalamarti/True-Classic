# Data Provenance and Synthetic Truth

The prototype uses synthetic data because campaign-level paid-media, Shopify, and inventory data is proprietary. The generator is transparent and reproducible with seed 42.

## Planted truths

- Revenue follows `vmax × spend / (half_spend + spend)`.
- `half_spend = 1.5 × reference budget`.
- `vmax = base ROAS × 2.5 × reference budget`.
- Meta platform revenue is planted at approximately 1.13x campaign-attributed revenue.
- Google platform revenue is planted at approximately 1.06x.
- Shopify paid revenue removes cross-channel overlap.
- Organic revenue averages approximately 20% of store total revenue.

`data/synthetic_truth.csv` contains the answer key used by automated recovery tests.

## Why budget variation is intentional

Budgets change every 12 days across a balanced 50%-180% range. This creates roughly 30%-36% spend CV per campaign, enough to identify response curvature. A production system would obtain this variation from historical buyer changes, geo tests, incrementality experiments, or controlled budget tests.

## Quality issues intentionally planted

- Three exact duplicates
- Four missing numeric values
- Five date gaps
- Platform-specific date and column formats
- Mismatched SKU identifiers
- Platform/store attribution differences
- Inventory constraints

No generated value is presented as a real True Classic result.
