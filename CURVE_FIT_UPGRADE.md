# Response-Curve and Blended-ROAS Upgrade

This version replaces asserted diminishing-return constants with measured evidence.

- Synthetic revenue now saturates in absolute spend through a planted Michaelis-Menten curve.
- Configured budgets change in balanced 12-day blocks, producing enough spend variation to identify campaign curves.
- SciPy fits `vmax` and `half_spend` from each campaign's history.
- The API reports fit quality, observed spend range, and recovery error against `data/synthetic_truth.csv`.
- XGBoost supplies the forward baseline; fitted curves supply incremental shape.
- Unidentified campaigns are frozen.
- Recommendations are capped within historically tested spend.
- Shopify daily data supplies de-duplicated paid revenue, organic revenue, total revenue, and true blended ROAS.
- Eight tests validate the pipeline, planted truths, allocation optimality, constraints, and JSON safety.
