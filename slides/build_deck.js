const pptxgen = require("pptxgenjs");
const p = new pptxgen();
p.defineLayout({ name: "W", width: 13.33, height: 7.5 });
p.layout = "W";
p.author = "Candidate";
p.title = "True Classic — Paid Media Intelligence & Optimization";

// ---------- palette ----------
const INK   = "121317";   // near-black (dark slides)
const PANEL = "1B1D24";   // panel on dark
const LINEP = "2C2F38";   // hairline on dark
const CANVAS= "F4F4F5";   // light content canvas
const CARD  = "FFFFFF";
const HAIR  = "E4E4E8";
const TEXT  = "17181C";    // dark text on light
const MUT   = "6A6C74";    // muted on light
const MUTD  = "9EA0AA";    // muted on dark
const ACCENT= "E23A2E";    // signal red — brand emphasis / cut / risk
const GREEN = "13915C";    // scale-up / positive / validated
const FONT  = "Arial";

const W = 13.33, H = 7.5, LM = 0.55, CW = W - LM * 2;

function pageNum(slide, n, dark) {
  slide.addText(
    [
      { text: `${n}`, options: { color: dark ? "FFFFFF" : TEXT, bold: true } },
      { text: `  /  04`, options: { color: dark ? MUTD : MUT } },
    ],
    { x: W - 1.7, y: H - 0.5, w: 1.15, h: 0.3, align: "right", fontFace: FONT, fontSize: 10, margin: 0 }
  );
}
function kicker(slide, txt, dark) {
  slide.addText(txt, {
    x: LM, y: 0.44, w: CW - 1.8, h: 0.3, align: "left", margin: 0,
    fontFace: FONT, fontSize: 11, bold: true, charSpacing: 3,
    color: dark ? MUTD : MUT,
  });
}
function softShadow() {
  return { type: "outer", color: "8A8A93", blur: 9, offset: 3, angle: 90, opacity: 0.28 };
}

// =====================================================================
// SLIDE 1 — TITLE + FRAME (dark)
// =====================================================================
{
  const s = p.addSlide();
  s.background = { color: INK };

  s.addText(
    [
      { text: "TRUE CLASSIC", options: { color: ACCENT, bold: true } },
      { text: "     AI SOLUTIONS ARCHITECT  ·  CANDIDATE EXERCISE", options: { color: MUTD } },
    ],
    { x: LM, y: 0.5, w: CW, h: 0.32, fontFace: FONT, fontSize: 12, charSpacing: 3, margin: 0 }
  );

  s.addText("Paid Media Intelligence\n& Optimization", {
    x: LM, y: 1.02, w: 9.6, h: 1.5, fontFace: FONT, fontSize: 41, bold: true,
    color: "FFFFFF", lineSpacingMultiple: 0.98, margin: 0,
  });

  s.addText(
    "Four fragmented ad platforms → one accountable budget decision — with a human in the loop.",
    { x: LM, y: 2.62, w: 10.4, h: 0.45, fontFace: FONT, fontSize: 16, color: "E7E7EA", margin: 0 }
  );

  s.addText(
    [
      { text: "The two-sided bet:  ", options: { color: ACCENT, bold: true } },
      { text: "stop overspending saturated placements — without starving channels that still have room to scale.", options: { color: MUTD, italic: true } },
    ],
    { x: LM, y: 3.14, w: 11.6, h: 0.4, fontFace: FONT, fontSize: 13.5, margin: 0 }
  );

  s.addText("SUCCESS IS THREE NUMBERS", {
    x: LM, y: 3.78, w: CW, h: 0.28, fontFace: FONT, fontSize: 11, bold: true,
    charSpacing: 3, color: MUTD, margin: 0,
  });

  const metrics = [
    { tag: "01  ·  PRIMARY",   val: "≥ 4.0x", lab: "Blended ROAS", sub: "the North Star — every dollar accountable", c: GREEN },
    { tag: "02  ·  SECONDARY", val: "≤ $55",  lab: "New-customer CPA", sub: "grow the top of funnel, within ceiling", c: "FFFFFF" },
    { tag: "03  ·  TERTIARY",  val: "100%",   lab: "Efficient utilization", sub: "no wasted spend, no under-delivery", c: "FFFFFF" },
  ];
  const cgap = 0.28, cw = (CW - cgap * 2) / 3, cy = 4.2, ch = 1.72;
  metrics.forEach((m, i) => {
    const x = LM + i * (cw + cgap);
    s.addShape(p.ShapeType.roundRect, { x, y: cy, w: cw, h: ch, rectRadius: 0.08, fill: { color: PANEL }, line: { color: LINEP, width: 1 } });
    s.addText(m.tag, { x: x + 0.28, y: cy + 0.2, w: cw - 0.5, h: 0.26, fontFace: FONT, fontSize: 10.5, bold: true, charSpacing: 2, color: m.c === GREEN ? GREEN : MUTD, margin: 0 });
    s.addText(m.val, { x: x + 0.26, y: cy + 0.48, w: cw - 0.5, h: 0.6, fontFace: FONT, fontSize: 33, bold: true, color: m.c, margin: 0 });
    s.addText(m.lab, { x: x + 0.28, y: cy + 1.06, w: cw - 0.5, h: 0.28, fontFace: FONT, fontSize: 13.5, bold: true, color: "FFFFFF", margin: 0 });
    s.addText(m.sub, { x: x + 0.28, y: cy + 1.33, w: cw - 0.5, h: 0.32, fontFace: FONT, fontSize: 10.5, color: MUTD, margin: 0 });
  });

  s.addText(
    [
      { text: "RUNNING END-TO-END   ", options: { color: ACCENT, bold: true, charSpacing: 2 } },
      { text: "Meta + Google  ·  8 campaigns  ·  120 days  ·  FastAPI + React  ·  XGBoost · SciPy · OpenAI gpt-5-mini", options: { color: MUTD } },
    ],
    { x: LM, y: 6.42, w: CW, h: 0.3, fontFace: FONT, fontSize: 11.5, margin: 0 }
  );
  pageNum(s, "01", true);

  s.addNotes(
    "The brief is deliberately ambiguous, so I frame it first. The job is one sentence: turn four fragmented ad platforms into one accountable budget decision, with a human approving before anything executes. " +
    "The real difficulty is a two-sided risk — overspending saturated placements versus starving channels that could still scale — so my whole system is built to see both edges at once. " +
    "I optimize for exactly the three numbers the brief names, in priority order: blended ROAS at or above 4.0x is the North Star; new-customer CPA stays under a $55 ceiling so we don't buy growth at any price; and utilization hits 100% so no budget is wasted or left undelivered. " +
    "Scope is honest and narrow: Meta plus Google, 8 campaigns, 120 days, running end-to-end on the stack shown. Everything on the next three slides is code I can run, not a diagram."
  );
}

// =====================================================================
// SLIDE 2 — ARCHITECTURE (light)
// =====================================================================
{
  const s = p.addSlide();
  s.background = { color: CANVAS };
  kicker(s, "SYSTEM ARCHITECTURE", false);
  s.addText("One pipeline: fragmented exports → an accountable decision", {
    x: LM, y: 0.86, w: CW, h: 0.55, fontFace: FONT, fontSize: 27, bold: true, color: TEXT, margin: 0,
  });
  s.addText("Every stage is running code — Pandas, XGBoost, SciPy, a deterministic allocator. The LLM sits outside the decision loop.", {
    x: LM, y: 1.44, w: CW, h: 0.34, fontFace: FONT, fontSize: 13, color: MUT, margin: 0,
  });

  const stages = [
    { mod: "M1", name: "INGEST & UNIFY", lines: ["Pandas adapters map Meta + Google schemas into one campaign fact", "SKU reconciliation across mismatched IDs", "Flags duplicates, imputes gaps, checks dates & attribution conflicts"] },
    { mod: "M2", name: "FORECAST", lines: ["XGBoost Revenue Regressor v2", "Lagged + rolling features; leakage-safe", "Chronological holdout: MAE / MAPE / R² + 80% band"] },
    { mod: "M2", name: "RESPONSE CURVES", lines: ["SciPy Michaelis–Menten per campaign", "revenue = vmax · spend / (half + spend)", "Identifiability-gated; no extrapolation"] },
    { mod: "M3", name: "ALLOCATE", lines: ["Discrete marginal-revenue allocator", "Preserves the budget envelope", "Guardrails: ROAS · NC-CPA · prospecting · inventory"] },
    { mod: "✓", name: "APPROVE → EXECUTE", lines: ["React approval view; adjust & recalculate", "Human approves before anything runs", "Stubbed Meta / Google payloads"] },
  ];
  const g = 0.2, cw = (CW - g * 4) / 5, cy = 2.02, ch = 2.66;
  stages.forEach((st, i) => {
    const x = LM + i * (cw + g);
    const isExec = i === 4;
    s.addShape(p.ShapeType.roundRect, { x, y: cy, w: cw, h: ch, rectRadius: 0.07, fill: { color: CARD }, line: { color: HAIR, width: 1 }, shadow: softShadow() });
    // module chip
    s.addShape(p.ShapeType.roundRect, { x: x + 0.2, y: cy + 0.22, w: isExec ? 0.42 : 0.5, h: 0.3, rectRadius: 0.05, fill: { color: isExec ? GREEN : INK } });
    s.addText(st.mod, { x: x + 0.2, y: cy + 0.22, w: isExec ? 0.42 : 0.5, h: 0.3, align: "center", valign: "middle", fontFace: FONT, fontSize: 11, bold: true, color: "FFFFFF", margin: 0 });
    s.addText(st.name, { x: x + 0.2, y: cy + 0.62, w: cw - 0.4, h: 0.5, fontFace: FONT, fontSize: 12.5, bold: true, color: TEXT, margin: 0, lineSpacingMultiple: 0.95 });
    s.addText(
      st.lines.map((t, k) => ({ text: t, options: { bullet: { code: "2022", indent: 10 }, breakLine: true, paraSpaceAfter: k === st.lines.length - 1 ? 0 : 4 } })),
      { x: x + 0.2, y: cy + 1.2, w: cw - 0.38, h: ch - 1.35, fontFace: FONT, fontSize: 8.6, color: MUT, margin: 0, lineSpacingMultiple: 0.98, valign: "top" }
    );
    if (i < 4) {
      s.addText("›", { x: x + cw - 0.02, y: cy, w: g + 0.04, h: ch, align: "center", valign: "middle", fontFace: FONT, fontSize: 20, bold: true, color: "B9BAC1", margin: 0 });
    }
  });

  // Attribution reconciliation band
  const by = 4.98, bh = 0.98;
  s.addShape(p.ShapeType.roundRect, { x: LM, y: by, w: CW, h: bh, rectRadius: 0.07, fill: { color: "FFFFFF" }, line: { color: HAIR, width: 1 }, shadow: softShadow() });
  s.addText(
    [
      { text: "ATTRIBUTION IS RECONCILED, NOT TRUSTED", options: { color: ACCENT, bold: true, charSpacing: 1.5 } },
    ],
    { x: LM + 0.26, y: by + 0.14, w: 4.5, h: 0.28, fontFace: FONT, fontSize: 11, margin: 0 }
  );
  const recon = [
    { t: "Platform-reported", d: "includes over-claim (Meta 1.13x · Google 1.06x)" },
    { t: "Paid-attributed", d: "campaign-normalized — used for modeling" },
    { t: "Shopify true blended", d: "de-duplicated paid + ~20% organic = source of truth" },
  ];
  const rw = (CW - 0.5 - 1.0) / 3;
  recon.forEach((r, i) => {
    const x = LM + 0.26 + i * (rw + 0.5);
    s.addText(
      [
        { text: r.t + "  ", options: { bold: true, color: TEXT } },
        { text: r.d, options: { color: MUT } },
      ],
      { x, y: by + 0.46, w: rw, h: 0.44, fontFace: FONT, fontSize: 10, margin: 0, valign: "top", lineSpacingMultiple: 0.95 }
    );
    if (i < 2) s.addText("→", { x: x + rw + 0.04, y: by + 0.44, w: 0.42, h: 0.4, align: "center", fontFace: FONT, fontSize: 15, bold: true, color: "B9BAC1", margin: 0 });
  });

  s.addText(
    [
      { text: "STACK   ", options: { color: TEXT, bold: true, charSpacing: 2 } },
      { text: "FastAPI  ·  SQLite / SQLAlchemy  ·  Pandas  ·  XGBoost  ·  SciPy  ·  React (no build step)  ·  OpenAI gpt-5-mini", options: { color: MUT } },
    ],
    { x: LM, y: 6.28, w: CW, h: 0.3, fontFace: FONT, fontSize: 11, margin: 0 }
  );
  pageNum(s, "02", false);

  s.addNotes(
    "This is the whole system on one slide, left to right, and every box is running code. " +
    "M1 ingests two genuinely different schemas — Meta and Google — normalizes them into one campaign fact, reconciles SKUs across mismatched IDs, and flags what it can't trust: duplicates, missing values imputed by campaign median, date gaps, attribution conflicts. " +
    "M2 is two models. XGBoost forecasts campaign revenue from lagged and rolling features, and it's leakage-safe — no same-day conversions or clicks as inputs — validated on a chronological holdout with MAE, MAPE, R-squared and an empirical 80% interval. Then SciPy fits a Michaelis-Menten diminishing-returns curve per campaign. " +
    "M3 is a deterministic marginal-revenue allocator that moves budget to the highest marginal return while preserving the total envelope and every guardrail. A human approves in React before anything executes, and execution is a stubbed payload — no real account is touched. " +
    "The band at the bottom is the differentiator: I never trust one attribution number. Platform-reported includes planted over-claim; I reconcile down to Shopify true blended ROAS — de-duplicated paid plus organic — as the source of truth."
  );
}

// =====================================================================
// SLIDE 3 — MODELS & TRADE-OFFS (light)
// =====================================================================
{
  const s = p.addSlide();
  s.background = { color: CANVAS };
  kicker(s, "MODELS & TRADE-OFFS", false);
  s.addText("Named models — and the calls I'd defend", {
    x: LM, y: 0.86, w: CW, h: 0.55, fontFace: FONT, fontSize: 27, bold: true, color: TEXT, margin: 0,
  });
  s.addText("“Machine learning” isn't an answer. Here are the exact models, what each is for, and where I chose a harder-but-honest option.", {
    x: LM, y: 1.44, w: CW, h: 0.34, fontFace: FONT, fontSize: 13, color: MUT, margin: 0,
  });

  // 3 model chips
  const models = [
    { n: "XGBoost Revenue Regressor v2", r: "Forecast", d: "Leakage-safe (no same-day proxies). Reports MAE / MAPE / R² + empirical 80% interval." },
    { n: "SciPy curve_fit · Michaelis–Menten", r: "Response curves", d: "Per-campaign diminishing returns. Recovery < 25% err vs planted truth; fit R² > 0.75." },
    { n: "OpenAI gpt-5-mini", r: "Buyer brief", d: "Grounded on validated fields only. Deterministic fallback if unreachable." },
  ];
  const mg = 0.2, mw = (CW - mg * 2) / 3, my = 2.0, mh = 1.16;
  models.forEach((m, i) => {
    const x = LM + i * (mw + mg);
    s.addShape(p.ShapeType.roundRect, { x, y: my, w: mw, h: mh, rectRadius: 0.06, fill: { color: INK } });
    s.addText(m.r.toUpperCase(), { x: x + 0.22, y: my + 0.16, w: mw - 0.44, h: 0.24, fontFace: FONT, fontSize: 9.5, bold: true, charSpacing: 2, color: ACCENT, margin: 0 });
    s.addText(m.n, { x: x + 0.22, y: my + 0.4, w: mw - 0.44, h: 0.3, fontFace: FONT, fontSize: 13, bold: true, color: "FFFFFF", margin: 0 });
    s.addText(m.d, { x: x + 0.22, y: my + 0.71, w: mw - 0.44, h: 0.42, fontFace: FONT, fontSize: 9.6, color: MUTD, margin: 0, lineSpacingMultiple: 0.98 });
  });

  // Left: 2x2 trade-offs
  const tos = [
    { n: "01", t: "Decide budget, not spend", d: "Spend is a modeled outcome, not a lever. The decision variable is configured daily budget." },
    { n: "02", t: "Freeze, don't fabricate", d: "2 of 8 campaigns fail curve identification — they're frozen, not given an invented curve." },
    { n: "03", t: "Stay inside the evidence", d: "No recommendation beyond a campaign's observed spend range. Correlational data, honest bounds." },
    { n: "04", t: "LLM out of the loop", d: "It translates numbers already validated by the optimizer. It never forecasts or allocates." },
  ];
  const colX = LM, colW = 6.05;
  const tw = (colW - 0.24) / 2, th = 1.36, tgx = 0.24, tgy = 0.2, ty0 = 3.42;
  tos.forEach((to, i) => {
    const cx = colX + (i % 2) * (tw + tgx);
    const cyy = ty0 + Math.floor(i / 2) * (th + tgy);
    s.addShape(p.ShapeType.roundRect, { x: cx, y: cyy, w: tw, h: th, rectRadius: 0.06, fill: { color: CARD }, line: { color: HAIR, width: 1 }, shadow: softShadow() });
    s.addText(to.n, { x: cx + 0.2, y: cyy + 0.16, w: 0.7, h: 0.34, fontFace: FONT, fontSize: 17, bold: true, color: ACCENT, margin: 0 });
    s.addText(to.t, { x: cx + 0.2, y: cyy + 0.52, w: tw - 0.4, h: 0.3, fontFace: FONT, fontSize: 12.5, bold: true, color: TEXT, margin: 0 });
    s.addText(to.d, { x: cx + 0.2, y: cyy + 0.82, w: tw - 0.38, h: 0.5, fontFace: FONT, fontSize: 9.6, color: MUT, margin: 0, lineSpacingMultiple: 0.98, valign: "top" });
  });

  // Right: diminishing-returns curve chart
  const chX = LM + colW + 0.35, chW = CW - colW - 0.35, chY = 3.42, chH = 2.92;
  s.addShape(p.ShapeType.roundRect, { x: chX, y: chY, w: chW, h: chH, rectRadius: 0.06, fill: { color: CARD }, line: { color: HAIR, width: 1 }, shadow: softShadow() });
  s.addText("Diminishing returns → move the next dollar", { x: chX + 0.24, y: chY + 0.16, w: chW - 0.48, h: 0.3, fontFace: FONT, fontSize: 12.5, bold: true, color: TEXT, margin: 0 });
  s.addText("Same spend, different marginal return. The allocator funds slope, not size.", { x: chX + 0.24, y: chY + 0.46, w: chW - 0.48, h: 0.26, fontFace: FONT, fontSize: 9.5, color: MUT, margin: 0 });

  const xs = []; for (let x = 0; x <= 3000; x += 250) xs.push(x);
  const sat  = xs.map((x) => Math.round((13000 * x) / (500 + x)));   // saturated: high size, low slope
  const head = xs.map((x) => Math.round((20500 * x) / (2900 + x)));  // headroom: still climbing
  s.addChart(
    p.ChartType.scatter,
    [
      { name: "Spend ($/day)", values: xs },
      { name: "Saturated — cut", values: sat },
      { name: "Headroom — fund", values: head },
    ],
    {
      x: chX + 0.16, y: chY + 0.78, w: chW - 0.34, h: chH - 0.98,
      chartColors: [ACCENT, GREEN],
      lineSize: 2.5, lineSmooth: true, lineDataSymbol: "none",
      showLegend: true, legendPos: "b", legendFontSize: 9, legendColor: MUT, legendFontFace: FONT,
      showTitle: false,
      valAxisTitle: "Expected revenue ($)", showValAxisTitle: true, valAxisTitleColor: MUT, valAxisTitleFontSize: 8, valAxisTitleFontFace: FONT,
      catAxisTitle: "Daily spend ($)", showCatAxisTitle: true, catAxisTitleColor: MUT, catAxisTitleFontSize: 8, catAxisTitleFontFace: FONT,
      catAxisLabelColor: MUT, catAxisLabelFontSize: 8, catAxisLabelFontFace: FONT,
      valAxisLabelColor: MUT, valAxisLabelFontSize: 8, valAxisLabelFontFace: FONT,
      valAxisMinVal: 0, valAxisMaxVal: 14000, valAxisMajorUnit: 3500,
      catAxisMinVal: 0, catAxisMaxVal: 3000, catAxisMajorUnit: 1000,
      valGridLine: { color: "EDEDF0", size: 1 }, catGridLine: { style: "none" },
    }
  );
  pageNum(s, "03", false);

  s.addNotes(
    "The brief says explicitly that 'machine learning' is not an answer, so I name everything. Three models, top row. XGBoost for the revenue forecast, deliberately leakage-safe — it can't peek at same-day conversions — and it ships its own error bars. SciPy fits a Michaelis-Menten saturation curve per campaign, and I can show it recovers the planted parameters within 25%. gpt-5-mini writes the buyer's plain-English brief, and it only ever sees numbers the optimizer already validated. " +
    "The four trade-offs are the calls I most expect to be challenged on. One: I decide on configured budget, not spend, because spend is an outcome I model, not a dial I turn. Two: when a campaign's spend never varied enough to identify a curve, I freeze it rather than fabricate one — two of my eight campaigns are frozen, and that's the honest answer. Three: I never recommend outside a campaign's observed spend range, because the data is correlational. Four: the LLM is strictly outside the decision loop. " +
    "The chart is the entire thesis in one picture. The red campaign has more total revenue but its curve is flat — its marginal return is low. The green campaign is still climbing. So the next dollar goes to green. The allocator funds slope, not size."
  );
}

// =====================================================================
// SLIDE 4 — VALIDATION / SCOPE / ROADMAP (dark, closing)
// =====================================================================
{
  const s = p.addSlide();
  s.background = { color: INK };
  kicker(s, "VALIDATION  ·  SCOPE  ·  ROADMAP", true);
  s.addText("Proven on planted truth. What two more weeks buys.", {
    x: LM, y: 0.86, w: CW, h: 0.55, fontFace: FONT, fontSize: 27, bold: true, color: "FFFFFF", margin: 0,
  });
  s.addText("Synthetic data with a known answer key — so the pipeline is validated against ground truth, not just demonstrated.", {
    x: LM, y: 1.44, w: CW, h: 0.34, fontFace: FONT, fontSize: 13, color: MUTD, margin: 0,
  });

  const cg = 0.28, cw = (CW - cg * 2) / 3, cy = 2.0, ch = 3.92;
  const cols = [
    {
      head: "VALIDATED", c: GREEN,
      items: [
        ["8 / 8", "automated tests pass — full ingest → execution workflow"],
        ["< 25% err", "curve recovery vs planted truth; fit R² > 0.75"],
        ["1.13x / 1.06x", "planted Meta / Google over-claim recovered"],
        ["greedy = optimum", "allocator matches brute force on a concave grid"],
      ],
    },
    {
      head: "REAL vs MOCKED", c: "FFFFFF",
      items: [
        ["REAL", "ingestion, quality flags, XGBoost forecast, SciPy curves, optimizer, approval, payloads, AI brief"],
        ["MOCKED", "synthetic source data; platform auth not connected; execution stubbed"],
        ["TRANSPARENT", "every planted value documented; nothing shown as a real result"],
      ],
    },
    {
      head: "NEXT — 2 WEEKS", c: ACCENT,
      items: [
        ["01", "Live Meta + Google API reads into an immutable raw layer"],
        ["02", "Budget experiments / geo-holdouts to un-freeze the 2 frozen campaigns"],
        ["03", "Bayesian hierarchical pooling → calibrated intervals"],
        ["04", "Idempotent, reversible execution (sandbox first)"],
        ["05", "Add Amazon Ads — 14-day window, TACOS"],
      ],
    },
  ];
  cols.forEach((col, ci) => {
    const x = LM + ci * (cw + cg);
    s.addShape(p.ShapeType.roundRect, { x, y: cy, w: cw, h: ch, rectRadius: 0.07, fill: { color: PANEL }, line: { color: LINEP, width: 1 } });
    s.addText(col.head, { x: x + 0.26, y: cy + 0.22, w: cw - 0.5, h: 0.3, fontFace: FONT, fontSize: 12, bold: true, charSpacing: 2, color: col.c, margin: 0 });
    // separator via whitespace (no accent line)
    let yy = cy + 0.66;
    const rowH = (ch - 0.9) / col.items.length;
    col.items.forEach((it) => {
      s.addText(it[0], { x: x + 0.26, y: yy, w: cw - 0.52, h: 0.26, fontFace: FONT, fontSize: 13, bold: true, color: col.c === "FFFFFF" ? "FFFFFF" : col.c, margin: 0 });
      s.addText(it[1], { x: x + 0.26, y: yy + 0.27, w: cw - 0.5, h: rowH - 0.3, fontFace: FONT, fontSize: 10, color: MUTD, margin: 0, lineSpacingMultiple: 0.98, valign: "top" });
      yy += rowH;
    });
  });

  s.addText(
    [
      { text: "Think clearly  ·  build with AI  ·  defend every number.", options: { color: "FFFFFF", bold: true } },
      { text: "   Repo, README, and 8 passing tests included.", options: { color: MUTD } },
    ],
    { x: LM, y: 6.06, w: CW, h: 0.32, fontFace: FONT, fontSize: 12.5, margin: 0 }
  );
  pageNum(s, "04", true);

  s.addNotes(
    "I built on synthetic data with a planted answer key on purpose — it lets me validate the pipeline against ground truth instead of just showing it move. " +
    "Left column, the proof: eight of eight tests pass across the full ingest-to-execution path; the SciPy curves recover the planted parameters within 25% with R-squared above 0.75; the pipeline recovers the exact platform over-claim I planted, 1.13x for Meta and 1.06x for Google; and my greedy allocator provably equals the brute-force optimum on a concave grid. " +
    "Middle column, radical transparency about what's real versus mocked — real modeling and optimization end to end, mocked source data and stubbed execution, and every planted value documented. " +
    "Right column is the roadmap, ordered by what most limits trust today, not by what's fun to build: live API reads first, because until the input is real every number is a demonstration; then budget experiments to earn the right to un-freeze those two campaigns; hierarchical pooling for calibrated intervals; safe reversible execution; and Amazon as a genuinely different third platform. That ordering is itself the argument."
  );
}

p.writeFile({ fileName: __dirname + "/TrueClassic_PaidMedia_Slides.pptx" }).then((f) => console.log("WROTE", f));
