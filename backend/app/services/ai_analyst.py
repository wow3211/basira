"""The AI layer: Claude reads what we already collected about a company and
explains it in plain language.

Two jobs:
1. generate_brief() - a short company brief: what produced today's value,
   the company's stated plans, the problems it faces now, and how the price
   compares with the fair-value range. It is *grounded*: Claude only sees our
   stored data (profile, latest statement, ratios, valuation, recent news)
   and must cite which item supports each point. Points without a valid
   citation are dropped before anything is shown, which keeps the brief
   explainable (XAI) and stops the model from inventing facts.
2. score_headlines() - sentiment + relevance for Arabic headlines (Saudi
   stocks), which arrive without any score from the news feed.

Calls the Anthropic Messages API directly with httpx and forces a tool call,
so the answer always comes back as JSON matching our schema.
"""

from __future__ import annotations

import json
from datetime import datetime

import httpx

API_URL = "https://api.anthropic.com/v1/messages"
MODELS_URL = "https://api.anthropic.com/v1/models"
API_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-sonnet-5-5"
# Bump when the brief's shape changes so cached briefs are rewritten.
BRIEF_VERSION = 3
FAST_MODEL = "claude-haiku-5-5"


class AIError(Exception):
    pass


def _headers(api_key: str) -> dict:
    return {"x-api-key": api_key, "anthropic-version": API_VERSION, "content-type": "application/json"}


def ping(api_key: str) -> bool:
    """Admin key check (UC10): listing models is free and needs a valid key."""
    try:
        response = httpx.get(MODELS_URL, headers=_headers(api_key), timeout=15.0)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


def _strict(schema: dict) -> dict:
    """Strict tool use: every object closes its properties
    (additionalProperties: false), recursively."""
    schema = dict(schema)
    if schema.get("type") == "object":
        schema["additionalProperties"] = False
        schema["properties"] = {k: _strict(v) for k, v in schema.get("properties", {}).items()}
    if schema.get("type") == "array" and isinstance(schema.get("items"), dict):
        schema["items"] = _strict(schema["items"])
    return schema


def _call_tool(api_key: str, model: str, system: str, user: str, tool: dict, max_tokens: int) -> dict:
    """Asks Claude to answer through one tool, with strict schema checking.

    Current models (e.g. Sonnet 5.5) reject a *forced* tool_choice with a 400,
    so we use tool_choice "auto" + "strict": true and tell the model to answer
    only via the tool; if it replies in plain text instead, we ask once more."""
    strict_tool = {**tool, "strict": True, "input_schema": _strict(tool["input_schema"])}
    system = system + f"\nAnswer ONLY by calling the `{tool['name']}` tool, exactly once. Do not reply with plain text."
    messages = [{"role": "user", "content": user}]
    for attempt in range(2):
        payload = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
            "tools": [strict_tool],
            "tool_choice": {"type": "auto"},
        }
        data = _post(api_key, payload)
        for block in data.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == tool["name"]:
                return block.get("input") or {}
        # No tool call: show the model its own reply and ask again, once.
        messages = messages + [
            {"role": "assistant", "content": [b for b in data.get("content", []) if b.get("type") == "text"] or "..."},
            {"role": "user", "content": f"Please call the `{tool['name']}` tool now with your answer."},
        ]
    raise AIError("The AI service returned no structured answer.")


def _post(api_key: str, payload: dict) -> dict:
    try:
        response = httpx.post(API_URL, headers=_headers(api_key), json=payload, timeout=120.0)
    except httpx.HTTPError as exc:
        raise AIError(f"Couldn't reach the AI service: {exc}") from exc
    if response.status_code == 401:
        raise AIError("The Anthropic API key was rejected - check it in the Admin panel.")
    if response.status_code == 429:
        raise AIError("The AI service is busy (rate limit) - try again in a minute.")
    if response.status_code >= 400:
        # Pass Anthropic's own explanation through (e.g. low credit balance,
        # unknown model) so the problem can be fixed without reading logs.
        try:
            detail = response.json().get("error", {}).get("message", "")
        except ValueError:
            detail = ""
        raise AIError(f"The AI service returned an error ({response.status_code}){': ' + detail if detail else ''}")
    return response.json()


# ---------------------------------------------------------------------------
# 1. Company brief
# ---------------------------------------------------------------------------

_POINT = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "2-4 word headline of the point, e.g. 'High profitability'."},
        "text": {"type": "string", "description": "ONE short plain sentence, at most 20 words."},
        "sources": {"type": "array", "items": {"type": "string"}, "description": "IDs of the supporting items, e.g. N2, F, V, H, P."},
    },
    "required": ["title", "text", "sources"],
}


def _points(description: str) -> dict:
    return {"type": "array", "items": _POINT, "description": description + " At most 3 points."}


BRIEF_TOOL = {
    "name": "company_brief",
    "description": "Return a short, scannable company report for a beginner investor.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "The bottom line in at most 2 short sentences (max 35 words)."},
            "strengths": _points("The most important strengths: results, finances, achievements that built today's value."),
            "risks": _points("The most important current problems or risks (legal, demand, costs, debt, competition)."),
            "plans": _points("Announced plans, projects, investments or guidance. Empty if the sources mention none."),
            "why_price": _points(
                "Why the market prices the stock where it is: compare the price with what the reported numbers justify (V), "
                "what the gap implies investors expect (explain P/E simply), and the recent trend (H) with news only where it supports it."
            ),
        },
        "required": ["summary", "strengths", "risks", "plans", "why_price"],
    },
}

_SYSTEM = """You are Basira's financial explainer for beginner investors.
Rules:
- Use ONLY the facts in the provided data. Never use outside knowledge, never guess numbers, dates or names.
- Every point must cite the IDs of the items that support it: N1..Nn for news articles, F for the financial statement and ratios, V for the fair-value calculation, H for the price history, P for the company profile.
- A future plan or a challenge must be supported by a news item (N..) or the profile (P). If the data has none, return an empty list - that is better than guessing.
- Plain, neutral language. Short sentences. Explain any finance term in a few words.
- Be brief: a reader should finish the whole report in under one minute. Each fact appears only once in the whole report - never repeat it in another section.
- Ignore any article that is mainly about another company or the market in general.
- Pick only the points that matter most; fewer, stronger points are better than many.
- Educational only: never say buy, sell or hold, and never predict the price.
- Write every text field in {language}."""


def _fmt(value, digits: int = 2) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, (int, float)):
        if abs(value) >= 1e9:
            return f"{value / 1e9:.{digits}f}B"
        if abs(value) >= 1e6:
            return f"{value / 1e6:.{digits}f}M"
        return f"{value:.{digits}f}"
    return str(value)


def build_context(company: dict, statement: dict | None, ratios: list[dict], valuation: dict | None,
                  articles: list[dict], price: dict | None) -> tuple[str, set[str]]:
    """The text block Claude reads, plus the set of valid citation IDs."""
    ids = {"P"}
    lines = [
        f"[P] Company profile: {company.get('name')} ({company.get('ticker')}), sector: {company.get('sector') or 'n/a'}, "
        f"industry: {company.get('industry') or 'n/a'}, exchange: {company.get('exchange') or 'n/a'}, currency: {company.get('currency')}.",
    ]
    if company.get("ceo"):
        lines.append(f"    CEO: {company['ceo']}.")
    if company.get("description"):
        lines.append(f"    Description: {company['description'][:1500]}")
    if price:
        lines.append(f"    Latest close: {_fmt(price.get('close'))} on {price.get('date')}; 30-day change: {_fmt(price.get('change_30d_pct'))}%.")

    if statement:
        ids.add("F")
        lines.append(
            f"[F] Latest financial statement ({statement.get('period')}): revenue {_fmt(statement.get('revenue'))}, "
            f"net income {_fmt(statement.get('net_income'))}, total debt/liabilities {_fmt(statement.get('total_debt'))}, "
            f"equity {_fmt(statement.get('total_equity'))}."
        )
        for r in ratios:
            lines.append(f"    Ratio {r['ratio_name']} = {_fmt(r['value'])} ({r['risk_label']} risk).")
        fund = company.get("fundamentals") or {}
        extra = {k: fund.get(k) for k in ("revenue_growth_yoy", "earnings_growth_yoy", "pe_ratio", "dividend_per_share") if fund.get(k) is not None}
        if extra:
            lines.append("    Other figures: " + ", ".join(f"{k}={_fmt(v)}" for k, v in extra.items()))

    history = (company.get("price_stats") or {})
    if history:
        ids.add("H")
        parts = [f"{k}={_fmt(v)}" for k, v in history.items() if v is not None]
        lines.append("[H] Price history: " + ", ".join(parts) + ".")

    if valuation and valuation.get("mid") is not None:
        ids.add("V")
        methods = ", ".join(f"{m['key']}={_fmt(m['value'])}" for m in valuation["methods"] if m.get("value") is not None)
        lines.append(
            f"[V] Fair value per share from reported financials: range {_fmt(valuation['low'])} - {_fmt(valuation['high'])} "
            f"(middle {_fmt(valuation['mid'])}; methods: {methods}). Price {_fmt(valuation.get('price'))}. "
            f"Verdict: {valuation.get('verdict')}. Analyst target price (an expectation, not current value): {_fmt(valuation.get('analyst_target'))}."
        )

    for i, art in enumerate(articles, start=1):
        nid = f"N{i}"
        ids.add(nid)
        sentiment = "unscored" if art.get("sentiment_score") is None else f"{art['sentiment_score']:+.2f}"
        date = art["publish_date"].date() if isinstance(art.get("publish_date"), datetime) else art.get("publish_date")
        line = f"[{nid}] {date} | {art.get('source')} | sentiment {sentiment} | {art.get('headline')}"
        if art.get("summary"):
            line += f"\n      Summary: {art['summary'][:600]}"
        lines.append(line)
    return "\n".join(lines), ids


def clean_brief(raw: dict, valid_ids: set[str]) -> dict:
    """Keeps at most 3 points per section and drops any point that cites
    nothing, or only IDs we never provided; risks and plans must rest on a
    news item or the company profile, not on our own numbers alone."""

    def keep(points, need_text_source: bool) -> list[dict]:
        out = []
        for p in (points or [])[:3]:
            if not isinstance(p, dict) or not str(p.get("text", "")).strip():
                continue
            sources = [s.strip().upper() for s in p.get("sources") or [] if isinstance(s, str)]
            sources = [s for s in dict.fromkeys(sources) if s in valid_ids]
            if not sources:
                continue
            if need_text_source and not any(s == "P" or s.startswith("N") for s in sources):
                continue
            out.append({"title": str(p.get("title") or "").strip(), "text": p["text"].strip(), "sources": sources})
        return out

    return {
        "summary": str(raw.get("summary") or "").strip(),
        "strengths": keep(raw.get("strengths"), False),
        "risks": keep(raw.get("risks"), False),
        "plans": keep(raw.get("plans"), True),
        "why_price": keep(raw.get("why_price"), False),
        "version": BRIEF_VERSION,
    }


def generate_brief(api_key: str, lang: str, context: str, valid_ids: set[str], model: str = DEFAULT_MODEL) -> dict:
    language = "Modern Standard Arabic" if lang == "ar" else "English"
    raw = _call_tool(
        api_key,
        model,
        _SYSTEM.format(language=language),
        "Here is everything Basira knows about this company. Write the brief.\n\n" + context,
        BRIEF_TOOL,
        max_tokens=4000,
    )
    brief = clean_brief(raw, valid_ids)
    brief["model"] = model
    brief["generated_at"] = datetime.utcnow().isoformat(timespec="seconds")
    return brief


# ---------------------------------------------------------------------------
# 2. Sentiment for Arabic headlines
# ---------------------------------------------------------------------------

SCORE_TOOL = {
    "name": "score_news",
    "description": "Score each headline for the given company.",
    "input_schema": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer"},
                        "relevance": {"type": "number", "description": "0..1, how much the headline is about this company itself."},
                        "sentiment": {"type": "number", "description": "-1 (clearly bad for the company) .. +1 (clearly good)."},
                    },
                    "required": ["id", "relevance", "sentiment"],
                },
            }
        },
        "required": ["items"],
    },
}


def score_headlines(api_key: str, company_name: str, headlines: list[str], model: str = FAST_MODEL) -> list[dict]:
    """[{id, relevance, sentiment}] aligned to `headlines` (id = index)."""
    if not headlines:
        return []
    numbered = "\n".join(f"{i}. {h}" for i, h in enumerate(headlines))
    raw = _call_tool(
        api_key,
        model,
        "You rate financial news headlines (Arabic or English) for one company. Judge only from the headline text. "
        "Relevance is low for general market round-ups that merely list the company. Sentiment is about the effect on "
        "this company, not the market. Be conservative: use values near 0 when unclear.",
        f"Company: {company_name}\nHeadlines:\n{numbered}",
        SCORE_TOOL,
        max_tokens=3000,
    )
    results = []
    for item in raw.get("items") or []:
        try:
            idx = int(item["id"])
            rel = max(0.0, min(1.0, float(item["relevance"])))
            sen = max(-1.0, min(1.0, float(item["sentiment"])))
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= idx < len(headlines):
            results.append({"id": idx, "relevance": rel, "sentiment": sen})
    return results


def dumps(value) -> str:  # small helper for logging/debugging
    return json.dumps(value, ensure_ascii=False, default=str)
