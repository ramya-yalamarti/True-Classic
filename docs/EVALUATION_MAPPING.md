# Exercise Requirement Mapping

| Requirement | Prototype evidence |
|---|---|
| Two ad platforms | Meta and Google exports with different schemas and attribution fields |
| SKU reconciliation | Platform source IDs map to canonical product IDs |
| Missing/conflicting data | duplicates, imputations, date gaps, unmatched-state support, and attribution-conflict register |
| Real forecast | XGBoost trains live on lagged/rolling features with chronological validation |
| Per-channel signal | campaign and platform forecasts plus inventory and attribution context |
| Per-channel curve differences | curve selector switches any campaign into the chart; cross-channel comparison table contrasts fitted half-spend and revenue ceiling for Meta versus Google |
| Waste and underspend | two-sided utilization flags (capped-and-efficient, wasting spend, underspending) with wasted-spend and unspent-budget totals on Overview |
| Confidence | MAE, MAPE, R², and empirical 80% residual interval |
| Diminishing returns | raw data has absolute-spend saturation; SciPy fits campaign-specific curves |
| Observable curve trust | spend CV, observed range, fit R²/MAPE, and planted-truth recovery error |
| Budget recommendation | deterministic discrete marginal-revenue allocator |
| Safe constraints | budget envelope, true blended ROAS, NC-CPA, prospecting, max change, inventory, and no extrapolation |
| Marketer approval | approve, reject, adjust-and-recalculate, comments, and status |
| Execution path | safe stubbed Meta/Google payloads |
| AI-native workflow | XGBoost decision baseline, SciPy curve fitting, and a grounded OpenAI `gpt-5-mini` insight layer |
| Named models | XGBoost Revenue Regressor v2 (forecast), SciPy `curve_fit` Michaelis-Menten (response curves), OpenAI `gpt-5-mini` (buyer brief) |
| LLM adds real value | brief answers change / evidence / risk / what-to-watch — ranking simultaneous risk flags and naming a post-change trip-wire, neither of which the deterministic template can produce |
| Hallucination control | LLM receives only validated optimizer fields, is barred from introducing unsupplied numbers or naming statistical measures, and degrades to a deterministic template reported as `DETERMINISTIC_FALLBACK` |
