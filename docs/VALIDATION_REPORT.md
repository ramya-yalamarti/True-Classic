# Validation Report

Generated with seed 42 and 120 days per campaign.

## Diminishing returns visible in raw files

| Campaign | Observed spend range | ROAS at low-spend quartile | ROAS at high-spend quartile | Spend CV |
|---|---:|---:|---:|---:|
| M100 | $611–$1,953 | 4.37x | 3.10x | 34.6% |
| M101 | $421–$1,337 | 5.41x | 3.78x | 34.7% |
| M102 | $452–$1,572 | 5.14x | 3.68x | 35.1% |
| M103 | $319–$901 | 4.02x | 3.08x | 30.5% |
| G200 | $471–$1,537 | 6.16x | 4.26x | 34.3% |
| G201 | $161–$469 | 8.32x | 6.14x | 32.8% |
| G202 | $384–$1,297 | 5.94x | 4.02x | 36.4% |
| G203 | $368–$1,148 | 4.62x | 3.31x | 34.2% |

## Curve recovery against planted truth

All eight campaigns are identifiable. With the included seed, fitted `vmax` and `half_spend` errors remain below 25%, and fit R² remains above 0.75. The API exposes these diagnostics per campaign.

## Attribution truth recovery

Automated tests verify that aggregated platform-to-attributed revenue ratios recover the planted Meta 1.13x and Google 1.06x over-claim values within 25% relative error.

## Store-level metrics

The generated dataset produces three distinct views:

- platform-reported ROAS, which contains platform over-claim;
- paid-attributed ROAS, which is used for campaign modeling;
- Shopify true blended ROAS, which uses de-duplicated paid revenue plus organic revenue.

The platform-reported total is intentionally higher than Shopify total revenue, making the attribution gap observable.

## Automated verification

The test suite covers:

1. complete ingestion-to-execution workflow;
2. curve identifiability and planted-parameter recovery;
3. planted platform-bias recovery;
4. Shopify blended-ROAS source of truth;
5. budget envelope and safety constraints;
6. greedy allocator equality to brute-force optimum on a concave grid;
7. no NaN/Infinity in API responses;
8. issue-registry population.

Expected result: `8 passed`.
