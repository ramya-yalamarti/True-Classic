# True Classic Paid Media Intelligence & Optimization

A runnable take-home prototype for the **AI Solutions Architect — Paid Media Intelligence & Optimization** exercise.

The system ingests fragmented Meta, Google, Shopify, SKU-mapping, and inventory data; normalizes schemas; detects quality and attribution problems; trains a leakage-safe XGBoost revenue forecast; fits campaign-specific diminishing-return curves from observed spend; reallocates a fixed configured-budget envelope; and requires human approval before producing stubbed platform payloads.

## What is implemented

- Offline-safe React dashboard with no frontend build step
- FastAPI backend and OpenAPI documentation
- Pandas ingestion for mismatched Meta and Google schemas
- SKU reconciliation, duplicate removal, missing-value imputation, date-gap checks, and attribution-conflict flags
- Shopify daily store ledger with paid de-duplication, organic revenue, and true blended ROAS
- XGBoost revenue model using lagged and rolling features with a time-based holdout
- Campaign response curves fitted with SciPy using `revenue = vmax × spend / (half_spend + spend)`
- Curve-identifiability checks, fitted-parameter recovery scores, and observed-range extrapolation guardrails
- Per-campaign curve selector plus a cross-channel comparison of fitted half-spend and revenue ceiling
- Two-sided utilization flags separating capped-but-efficient campaigns from wasted spend and undelivered budget
- Discrete marginal-revenue allocator with budget, inventory, max-change, NC-CPA, prospecting-share, and blended-ROAS checks
- Approve, adjust-and-recalculate, reject, and audit workflow
- OpenAI `gpt-5-mini` buyer brief grounded only in validated optimizer output, with a deterministic fallback
- Stubbed Meta/Google execution payloads; no real account is modified
- Eight automated tests covering ingestion, recovery, optimizer optimality, constraints, NaN safety, and execution

## Quick start

### Windows

```bat
run.bat
```

### macOS / Linux

```bash
./run.sh
```

Open `http://localhost:8000`. API docs are at `http://localhost:8000/docs`.

### Docker

```bash
docker compose up --build
```

## Live-demo flow

1. **Load Demo Data** to regenerate and ingest the synthetic exports.
2. Open **Data Ingestion** to show schema normalization, SKU mapping, duplicates, missing values, date gaps, and attribution conflicts.
3. Open **Overview** to compare platform-reported ROAS with Shopify true blended ROAS.
4. Click **Run Forecast** to train XGBoost and generate the seven-day baseline.
5. Open **Budget Optimizer** to show fitted curve diagnostics, observed spend range, diminishing ROAS, and allocation guardrails.
6. Open **Approval Center** to approve, adjust, or reject recommendations and optionally generate an AI brief.
7. Click **Generate Execution Payloads** to show the safe stubbed integration contract.

## Synthetic data design

The exercise permits synthetic data. The generator plants known truths so the pipeline can be validated rather than merely demonstrated.

Included files:

- `data/meta_ads_sample.csv`
- `data/google_ads_sample.csv`
- `data/shopify_daily.csv`
- `data/sku_mapping.csv`
- `data/inventory.csv`
- `data/synthetic_truth.csv`

The generator creates 120 days for eight campaigns. Configured budgets change in 12-day blocks and produce roughly 30–36% spend variation. Revenue follows an absolute-spend saturation curve, so ROAS falls as spend increases. The generator also plants Meta platform over-claim at 1.13x and Google at 1.06x, then emits a Shopify ledger with cross-channel paid-revenue de-duplication and approximately 20% organic share.

Intentional quality issues include three duplicates, four missing values, five missing campaign dates, mismatched SKU taxonomies, attribution conflicts, and a high-stockout-risk SKU.

## Modeling approach

### Forecast baseline

XGBoost predicts campaign attributed revenue using known spend/budget controls plus lagged and rolling historical features. Same-day conversions, new customers, clicks, and impressions are not used as outcome-proxy features. Validation is a chronological holdout, with MAE, MAPE, R², and an empirical 80% residual interval.

### Diminishing-return curves

For each campaign, SciPy fits:

```text
revenue(spend) = vmax × spend / (half_spend + spend)
```

A curve is rejected when spend CV is below 15% or fewer than 30 observations are available. Identified curves return observed spend minimum/maximum, fit R², fit MAPE, fitted parameters, and planted-truth recovery error. The fitted curve shape is calibrated to the XGBoost seven-day baseline, connecting forecasting to allocation without hard-coded headroom constants.

### Optimization

The decision variable is **configured daily budget**. Expected spend remains a modeled outcome derived from recent utilization. A campaign is frozen at its current budget for either of two reasons: its curve did not identify, or no allocation increment fits inside its observed spend range. Recommended spend is clamped to stay within that observed range at **both** ends — the optimizer will not extrapolate above the highest tested spend or below the lowest — and high-inventory-risk products cannot receive incremental demand.

The allocator maximizes incremental paid-attributed revenue over discrete budget increments while preserving the configured-budget envelope. Final checks cover true blended ROAS, NC-CPA, minimum prospecting share, inventory, maximum campaign change, and no unmeasured extrapolation.

## True blended ROAS

The overview intentionally separates:

- **Platform-reported ROAS:** platform-attributed revenue ÷ spend
- **Paid-attributed ROAS:** campaign-normalized attributed revenue ÷ spend
- **True blended ROAS:** Shopify total revenue, including organic, ÷ spend

This prevents platform attribution from being mistaken for the store-level source of truth.

## LLM configuration

The buyer brief in the Approval Center is generated by **OpenAI `gpt-5-mini`**. No API key is bundled with this archive. To enable it:

```bash
cp .env.example .env
```

Then set `OPENAI_API_KEY` in `.env` and restart the server. The backend loads `.env` automatically at import.

| Variable | Purpose | Default |
|---|---|---|
| `OPENAI_API_KEY` | Enables the generated buyer brief | empty |
| `OPENAI_MODEL` | Model used for the brief | `gpt-5-mini` |
| `PORT` | Server port | `8000` |

### What the brief is for

Every recommendation already carries a deterministic explanation generated from the optimizer's own fields — the exact budgets, the fitted curve diagnostics, the spend range, the binding constraint. That text is the **audit trail**: precise, complete, and correct whether or not any model is reachable.

The LLM brief is a different artifact for a different reader. It is an **insight translator** — the same separation Meridian and PyMC-Marketing users apply on top of a statistical engine, where the model layer stays purely numeric and a language layer re-expresses finished output for a non-analyst. It answers four questions:

| Section | Question |
|---|---|
| `CHANGE` | What moves, and by how much |
| `EVIDENCE` | Why the data supports it, in business language rather than fit statistics |
| `RISK` | The single most important reason this could be the wrong call |
| `WATCH` | The metric to check afterwards, and the value that would mean it was wrong |

`RISK` and `WATCH` are where the language layer earns its place. A template concatenates facts in a fixed order; it cannot rank three simultaneous risk flags by which one threatens *this* decision, nor state a forward-looking trip-wire that appears in none of the fields. Those require reasoning over the set rather than retrieval from it.

**Hallucination control.** The LLM never forecasts, scores, or allocates budget — every number it sees has already been computed and validated by the optimizer. It receives one recommendation's campaign, platform, audience, SKU, current and proposed budget, current and projected ROAS, marginal ROAS, revenue impact, model confidence, risk flags, and the optimizer's own evidence note. The prompt (`explanations.py:_build_prompt`) forbids introducing any number not supplied, inventing causes, market conditions, or outcomes, and quoting statistical measures by name. If the key is absent or the call fails, the response falls back to a deterministic template built from the same fields and reports `mode: DETERMINISTIC_FALLBACK`, so the UI never presents unverified model output as if it came from the LLM.

## Tests

```bash
PYTHONPATH=backend pytest -q backend/tests/test_api.py
```

Expected result:

```text
8 passed
```

See `docs/VALIDATION_REPORT.md` for measured curve recovery, planted-bias recovery, store-level attribution checks, and test evidence.

## Real versus mocked

**Working:** ingestion, quality handling, storage, model training, forecast generation, curve fitting, optimizer, human review, AI/fallback brief, and payload generation.

**Mocked or simplified:** source data is synthetic; platform authentication is not connected; execution is stubbed; response curves use a two-parameter saturation family; uncertainty is residual-based; the allocator operates in daily increments rather than through a production experimentation platform.

## What I would build next with two more weeks

Ordered by what most limits the system's trustworthiness today, not by what is most interesting to build.

1. **Replace synthetic data with live reads.** Meta Marketing API and Google Ads API connectors with per-platform auth, rate-limit handling, and incremental backfill into an immutable raw layer. Until the input is real, every downstream number is a demonstration rather than a measurement.
2. **Widen the range campaigns can safely move within.** On the bundled dataset all eight curves identify, but two campaigns are still frozen at their current budget because no allocation increment fits inside their observed spend range — the constraint is the narrowness of what has actually been tested, not the fit. The honest fix is deliberate budget experiments and geo-holdouts to widen that range, plus experiment metadata so the fitter can distinguish a controlled test from ordinary drift. Loosening the identification threshold or the extrapolation guard would only hide the problem.
3. **Pool the curves hierarchically.** A Bayesian hierarchical model lets a low-variation campaign borrow shape from similar campaigns on the same platform and SKU, shrinking uncertainty instead of freezing the campaign outright, and gives calibrated intervals rather than empirical residual bands.
4. **Make execution safe rather than stubbed.** Idempotent writes against Meta and Google sandbox accounts, with rollback, retry semantics, role-based approval, and a retained audit trail. The payload contract already exists; what is missing is everything that makes a failed write recoverable.
5. **Add Amazon Ads as the third platform.** A 14-day attribution window and TACOS as the efficiency metric break the current two-platform assumptions in useful ways, and exercise the schema-normalization layer against a genuinely different shape.

**What I would deliberately not do yet:** move off SQLite, build a scheduler, or add more UI surface. None of those are the binding constraint while the data is synthetic and the causal evidence is correlational.
