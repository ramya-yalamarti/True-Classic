# Production Roadmap

1. Connect Meta, Google, Amazon, Microsoft, Shopify, GA4, and inventory APIs with secrets management, rate-limit handling, and incremental backfills.
2. Store immutable raw data and normalized facts in a cloud warehouse with dbt tests and lineage.
3. Add experiment metadata so curve identification distinguishes natural budget changes from controlled tests.
4. Use hierarchical or Bayesian response curves with campaign pooling and calibrated uncertainty.
5. Add incrementality and geo-holdout evidence to separate correlation from causal lift.
6. Introduce policy modes: preserve committed spend, efficiency-first underspend, or growth-first scaling.
7. Add role-based approvals, idempotent execution, rollback, monitoring, drift alerts, and audit retention.
8. Migrate the offline-safe UI to a standard React/Next.js build with authentication and accessibility testing.
