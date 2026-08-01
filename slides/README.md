# Interview Slides — Paid Media Intelligence & Optimization

The 3–5 slide deck for Part 1 of the case study. Four slides, built to be
delivered in under 10 minutes, then handed off to the live prototype walkthrough.

## Files

| File | Use |
|---|---|
| `TrueClassic_PaidMedia_Slides.pptx` | The deck — open in PowerPoint / Keynote / Google Slides. Speaker notes are on every slide. |
| `TrueClassic_PaidMedia_Slides_preview.pdf` | Backup / preview format (per the brief's "have a backup"). |
| `build_deck.js` | The generator. `node build_deck.js` rebuilds the `.pptx` — the slides themselves were produced with code. |

## The four slides

1. **The frame** — the one-sentence problem, the two-sided risk, and the three
   success metrics in priority order (Blended ROAS ≥ 4.0x, NC-CPA ≤ $55, 100%
   utilization). Scope stated honestly up front.
2. **System architecture** — the whole pipeline left to right (M1 ingest → M2
   forecast + response curves → M3 allocate → human approve → stubbed execute),
   plus the attribution-reconciliation model and the named stack.
3. **Models & trade-offs** — the three named models (XGBoost Revenue Regressor
   v2, SciPy `curve_fit` Michaelis–Menten, OpenAI `gpt-5-mini`) and the four
   engineering calls I expect to defend, with the diminishing-returns curve that
   is the whole allocation thesis in one picture.
4. **Validation, scope & roadmap** — what's proven against the planted answer
   key, what's real vs mocked, and what two more weeks buys (ordered by what most
   limits trust today).

Every number on the slides is one the prototype actually computes — see the repo
root `README.md`, `docs/VALIDATION_REPORT.md`, and the 8 passing tests.

## Rebuild

```bash
cd slides
npm install pptxgenjs   # if not already available
node build_deck.js
```
