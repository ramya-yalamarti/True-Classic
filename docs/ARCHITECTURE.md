# High-Level Architecture

1. **Source ingestion:** Meta, Google, Shopify daily, SKU mapping, and inventory CSVs enter FastAPI endpoints. Pandas adapters map platform-specific names into one campaign schema.
2. **Quality and identity layer:** duplicates are removed, numeric gaps are imputed by campaign median, dates are validated, SKU IDs are mapped to canonical products, and attribution conflicts or missing dates are registered.
3. **Storage:** normalized campaign facts, store-level Shopify totals, inventory, issues, model runs, recommendations, and execution logs are stored in SQLite through SQLAlchemy.
4. **Forecasting:** XGBoost trains on a chronological split using planned spend/budget plus lagged and rolling features. It predicts a seven-day campaign attributed-revenue baseline with empirical uncertainty.
5. **Response modeling:** SciPy fits a Michaelis-Menten curve to each campaign's observed spend and attributed revenue. Low-variation campaigns are marked unidentifiable rather than receiving fabricated curves. Fitted shapes are calibrated to the XGBoost baseline.
6. **Store economics:** campaign-attributed revenue is reconciled to Shopify paid revenue through an observed de-duplication ratio, and organic revenue is added to calculate true blended ROAS.
7. **Optimization:** a deterministic discrete allocator moves configured budget toward the highest marginal revenue opportunities. It freezes unidentified campaigns, blocks untested extrapolation, preserves the budget envelope, and applies inventory and acquisition guardrails.
8. **Human control:** React displays assumptions, curve diagnostics, constraints, and recommendations. Marketers approve, reject, or adjust; adjusted values are recalculated before approval.
9. **Execution boundary:** only approved recommendations become stubbed platform payloads. The optional LLM is outside the decision loop and summarizes validated values only.
