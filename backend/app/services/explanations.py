from __future__ import annotations

import json
import os
from typing import Any
from sqlalchemy.orm import Session

from ..models import Recommendation


# The LLM is an insight translator, not a decision maker. It receives only fields the
# optimizer already computed and validated, and is asked to re-express them for a
# different reader — never to recompute, rank, or extend them.
ROLE = """You are a senior paid-media analyst writing to the media buyer who owns this
campaign. They have about thirty seconds and must decide whether to approve this budget
change before it goes to the platform."""

TASK = """Write four short labelled sections in plain business language:

CHANGE - what moves and by how much, in one sentence.
EVIDENCE - why the data supports it. Translate statistics into business meaning: a fit
  R-squared or a coefficient of variation means nothing to this reader, but "we have run
  this campaign across a wide range of daily spend for four months, so this is measured
  rather than extrapolated" does.
RISK - the single most important reason this could be the wrong call. Draw it from the
  risk flags and the constraint that bound the allocation; if several apply, lead with
  the one that most threatens this specific decision.
WATCH - the one metric the buyer should check after the change, and roughly what value
  would suggest it was the wrong call."""

RULES = """Rules:
- Use only the values supplied below. Never introduce a number that does not appear here.
- Do not invent causes, market conditions, competitor activity, seasonality, or outcomes.
- Do not echo raw field names or restate the figures as a list; the buyer can already see
  them on screen. Write prose that adds interpretation.
- Never quote a statistical measure by name. R-squared, coefficient of variation, spend CV,
  and observation counts must not appear; express what they imply about confidence instead.
  Money figures and ROAS multiples are fine to cite.
- If a field is absent, omit that point rather than guessing.
- Under 120 words total."""


def _build_prompt(rec: Recommendation) -> str:
    """Assemble the grounded prompt from validated optimizer output only."""
    try:
        flags = json.loads(rec.risk_flags or "[]")
    except (ValueError, TypeError):
        flags = []

    direction = "reduce" if rec.budget_change < 0 else "increase"
    facts = [
        f"Campaign: {rec.campaign_name} ({rec.platform}, {rec.audience_type}, SKU {rec.canonical_sku})",
        f"Proposed action: {direction} configured daily budget from ${rec.current_budget:,.0f} to ${rec.proposed_budget:,.0f}",
        f"Current campaign ROAS: {rec.current_roas:.2f}x; projected after change: {rec.projected_roas:.2f}x",
        f"Marginal ROAS on the next dollar: {rec.marginal_roas:.2f}x",
        f"Projected daily paid-attributed revenue change: ${rec.projected_revenue_change:,.0f}",
        f"Model confidence: {rec.confidence}",
        f"Risk flags raised: {', '.join(flags) if flags else 'none'}",
        f"Optimizer's own evidence note: {rec.explanation}",
    ]

    return f"{ROLE}\n\n{TASK}\n\n{RULES}\n\nValidated optimizer output:\n" + "\n".join(
        f"- {line}" for line in facts
    )


def generate_ai_brief(session: Session, recommendation_id: int) -> dict[str, Any]:
    rec = session.get(Recommendation, recommendation_id)
    if not rec:
        raise ValueError("Recommendation not found")

    safe_fallback = (
        f"Recommended action: change {rec.campaign_name} on {rec.platform} from "
        f"${rec.current_budget:,.0f} to ${rec.proposed_budget:,.0f} per day. "
        f"The deterministic optimizer estimates projected ROAS of {rec.projected_roas:.2f}x "
        f"with a daily revenue impact of ${rec.projected_revenue_change:,.0f}. "
        f"A marketer should review inventory and campaign concentration before approval."
    )

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {"mode": "DETERMINISTIC_FALLBACK", "model": None, "brief": safe_fallback}

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-5-mini"),
            input=_build_prompt(rec),
        )
        text = (response.output_text or "").strip()
        return {"mode": "OPENAI", "model": os.getenv("OPENAI_MODEL", "gpt-5-mini"), "brief": text or safe_fallback}
    except Exception as exc:
        return {"mode": "DETERMINISTIC_FALLBACK", "model": None, "brief": safe_fallback, "warning": str(exc)}
