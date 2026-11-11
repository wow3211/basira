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
BRIEF_VERSION = 4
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
        "title": {"type": "string", "description": "2-4 word headline of the point."},
        "text": {"type": "string", "description": "ONE short punchy sentence, at most 25 words."},
        "sources": {"type": "array", "items": {"type": "string"}, "description": "IDs of the supporting items, e.g. N2, W3, F, V, H, P."},
    },
    "required": ["title", "text", "sources"],
}


def _points(description: str, most: int = 3) -> dict:
    return {"type": "array", "items": _POINT, "description": f"{description} At most {most} points."}


BRIEF_TOOL = {
    "name": "company_brief",
    "description": "Return the stock report as a short analysis thread for a beginner investor.",
    "input_schema": {
        "type": "object",
        "properties": {
            "hook": {"type": "string", "description": "One punchy opening line or question about this stock right now, max 12 words."},
            "what_happening": {"type": "string", "description": "'What is happening?' - 2-3 short sentences on the company's current situation."},
            "numbers": _points("The key figures, each with a comparison: this period vs the year-ago period (F), price change over time (H), price vs fair value (V). Every number must come from F, H or V."),
            "strengths": _points("Strengths that built today's value."),
            "risks": _points("Current problems and risks."),
            "plans": _points("Announced plans, projects, investments or guidance. Empty if the sources mention none."),
            "world": _points("How current world or economy events (W..) can affect THIS company - through its sector, costs, demand, rates or currency. Empty if no world item clearly matters for it.", 2),
            "why_price": _points("Why the market prices the stock where it is: price vs what the numbers justify (V), what the gap says about expectations (explain P/E simply), recent trend (H)."),
            "takeaway": {"type": "string", "description": "The bottom line in 1-2 neutral sentences, no advice."},
        },
        "required": ["hook", "what_happening", "numbers", "strengths", "risks", "plans", "world", "why_price", "takeaway"],
    },
}

STYLE = {
    "ar": (
        "Write in Arabic in the style of a popular Gulf stock-analysis thread on X: light Saudi/Gulf colloquial that any Arab "
        "reader understands (e.g. \"اللي\", \"عشان\", \"يعني\", \"هالشركة\"), short punchy lines, numbers with clear comparisons "
        "(this year vs last year, +x%), a simple explanation of any finance term, an occasional \"!\" for emphasis, no emojis."
    ),
    "en": "Write in English in the style of a sharp finance thread on X: punchy short lines, numbers with comparisons, simple explanations of any term, no emojis.",
}

_SYSTEM = """You are Basira's financial explainer for beginner investors.
Rules:
- Use ONLY the facts in the provided data. Never use outside knowledge, never guess numbers, dates or names.
- Every point must cite the IDs of the items that support it: N1..Nn company news, W1..Wn world/economy news, F financial statement and ratios, V fair-value calculation, H price history, P company profile.
- A plan or a risk taken from news must cite that news item. A world point must cite a W item and explain the link to this company.
- Each fact appears only once in the whole report. Fewer, stronger points beat many weak ones.
- Ignore company news that is mainly about another company.
- Educational only: never say buy, sell, hold, accumulate, never give price targets, and never write personal opinions (no "I bet", "I recommend").
- {style}"""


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
                  articles: list[dict], price: dict | None, world: list[dict] | None = None) -> tuple[str, set[str]]:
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
        ago = (company.get("fundamentals") or {}).get("year_ago")
        if ago:
            lines.append(
                f"    Same period one year earlier ({ago.get('period')}): revenue {_fmt(ago.get('revenue'))}, "
                f"net income {_fmt(ago.get('net_income'))}."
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
    for i, item in enumerate(world or [], start=1):
        wid = f"W{i}"
        ids.add(wid)
        date = item["publish_date"].date() if isinstance(item.get("publish_date"), datetime) else item.get("publish_date")
        lines.append(f"[{wid}] world/economy news {date} | {item.get('source')} | {item.get('headline')}")
    return "\n".join(lines), ids


def _keep(points, valid_ids: set[str], most: int = 3, need=None) -> list[dict]:
    """Points with at least one valid citation; `need` = a predicate one of
    the citations must satisfy (e.g. a world point must cite a W item)."""
    out = []
    for p in (points or [])[:most]:
        if not isinstance(p, dict) or not str(p.get("text", "")).strip():
            continue
        sources = [s.strip().upper() for s in p.get("sources") or [] if isinstance(s, str)]
        sources = [s for s in dict.fromkeys(sources) if s in valid_ids]
        if not sources or (need and not any(need(s) for s in sources)):
            continue
        out.append({"title": str(p.get("title") or "").strip(), "text": p["text"].strip(), "sources": sources})
    return out


def clean_brief(raw: dict, valid_ids: set[str]) -> dict:
    """Enforces the citations: a point without a valid source is dropped;
    numbers must come from our data (F/H/V), plans from news or the profile,
    world points from a world item."""
    return {
        "hook": str(raw.get("hook") or "").strip(),
        "what_happening": str(raw.get("what_happening") or "").strip(),
        "numbers": _keep(raw.get("numbers"), valid_ids, need=lambda s: s in ("F", "H", "V")),
        "strengths": _keep(raw.get("strengths"), valid_ids),
        "risks": _keep(raw.get("risks"), valid_ids),
        "plans": _keep(raw.get("plans"), valid_ids, need=lambda s: s == "P" or s.startswith("N")),
        "world": _keep(raw.get("world"), valid_ids, 2, need=lambda s: s.startswith("W")),
        "why_price": _keep(raw.get("why_price"), valid_ids),
        "takeaway": str(raw.get("takeaway") or "").strip(),
        "version": BRIEF_VERSION,
    }


def generate_brief(api_key: str, lang: str, context: str, valid_ids: set[str], model: str = DEFAULT_MODEL) -> dict:
    raw = _call_tool(
        api_key,
        model,
        _SYSTEM.format(style=STYLE["ar" if lang == "ar" else "en"]),
        "Here is everything Basira knows about this company. Write the brief.\n\n" + context,
        BRIEF_TOOL,
        max_tokens=4000,
    )
    brief = clean_brief(raw, valid_ids)
    brief["model"] = model
    brief["generated_at"] = datetime.utcnow().isoformat(timespec="seconds")
    return brief


# ---------------------------------------------------------------------------
# 2. "What is happening in the world" - daily market brief
# ---------------------------------------------------------------------------

MARKET_TOOL = {
    "name": "market_brief",
    "description": "Return today's world/economy brief for investors as a short analysis thread.",
    "input_schema": {
        "type": "object",
        "properties": {
            "hook": {"type": "string", "description": "One punchy opening line about the biggest story, max 12 words."},
            "events": _points("The most important world/economy events right now (energy, rates, inflation, wars, trade, big tech, elections). Explain each simply.", 4),
            "impact": _points("What these events can mean for markets and which sectors or kinds of companies feel it most, and why (e.g. higher diesel prices raise shipping costs).", 3),
            "watch": _points("What to watch next (upcoming decisions, data, deadlines) - only if a headline mentions it.", 2),
            "takeaway": {"type": "string", "description": "The bottom line in 1-2 neutral sentences, no advice."},
        },
        "required": ["hook", "events", "impact", "watch", "takeaway"],
    },
}

_MARKET_SYSTEM = """You are Basira's market explainer for beginner investors.
Rules:
- Use ONLY the headlines provided (W1..Wn). Never add outside facts, numbers or names.
- Every point cites the W items it is based on.
- Ignore celebrity, lifestyle and single-company gossip; focus on what moves markets.
- Educational only: no buy/sell advice, no price targets, no personal opinions.
- {style}"""


def generate_market_brief(api_key: str, lang: str, headlines: list[dict], model: str = DEFAULT_MODEL) -> dict:
    ids = set()
    lines = []
    for i, item in enumerate(headlines, start=1):
        wid = f"W{i}"
        ids.add(wid)
        date = item["publish_date"].date() if isinstance(item.get("publish_date"), datetime) else item.get("publish_date")
        lines.append(f"[{wid}] {date} | {item.get('source')} | {item.get('headline')}")
    raw = _call_tool(
        api_key,
        model,
        _MARKET_SYSTEM.format(style=STYLE["ar" if lang == "ar" else "en"]),
        "Today's world and economy headlines:\n" + "\n".join(lines),
        MARKET_TOOL,
        max_tokens=3000,
    )
    return {
        "hook": str(raw.get("hook") or "").strip(),
        "events": _keep(raw.get("events"), ids, 4),
        "impact": _keep(raw.get("impact"), ids, 3),
        "watch": _keep(raw.get("watch"), ids, 2),
        "takeaway": str(raw.get("takeaway") or "").strip(),
        "model": model,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
    }


# ---------------------------------------------------------------------------
# 2b. Sector study - several companies compared on official quarterly numbers
# ---------------------------------------------------------------------------

STUDY_TOOL = {
    "name": "sector_study",
    "description": "Explain a comparison of several companies' quarterly numbers as a short analysis thread.",
    "input_schema": {
        "type": "object",
        "properties": {
            "hook": {"type": "string", "description": "One punchy opening question about what the numbers show, max 14 words."},
            "what_happening": {"type": "string", "description": "2-3 short sentences: what happened this quarter for this group."},
            "numbers": _points("The key figures, each company or the total with a clear year-over-year comparison. Every number must appear in the data.", 6),
            "reveal": _points("What the numbers reveal when put together, e.g. spending growing much faster than the cash the business produces, profits growing faster than sales, or margins under pressure, and why it matters for a beginner.", 3),
            "standouts": _points("Companies that stand out from the group (strongest, most exposed, least exposed) and why, with numbers.", 3),
            "takeaway": {"type": "string", "description": "The bottom line in 1-2 neutral sentences, no advice."},
        },
        "required": ["hook", "what_happening", "numbers", "reveal", "standouts", "takeaway"],
    },
}

_STUDY_SYSTEM = """You are Basira's market explainer for beginner investors.
You receive official quarterly figures (from SEC filings) for a group of companies, already calculated.
Rules:
- Use ONLY the numbers given. Never add outside facts, numbers, reasons, names or market reactions.
- Every point cites the IDs it is based on: a ticker (e.g. AMZN) or TOTAL for the combined figures.
- Explain each term simply the first time: operating cash flow = cash the business brings in from its operations;
  capital expenditure (capex) = money spent on long-term assets such as factories, data centers or networks;
  net margin = how much of every 100 of sales is left as profit;
  free cash flow = what is left after capex.
- Round to one decimal, write amounts as billions of dollars, and always compare with the same quarter last year.
- Educational only: no buy/sell advice, no price targets, no personal opinions, no predictions.
- {style}"""


def _b(v) -> str:
    return "n/a" if v is None else f"{v / 1e9:,.1f}B"


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:+.1f}%"


def study_context(data: dict) -> tuple[str, set[str]]:
    focus = data.get("focus", "cash")
    lines = [f"Group: {data['title']['en']}. Quarter: {data['quarter']} compared with {data['prev_quarter']}. Amounts in USD. "
             f"Focus: {'profit (net income and margin; capex and operating cash flow matter less here)' if focus == 'profit' else 'cash flow and capital spending'}."]
    ids = {"TOTAL"}

    def part(label, r, key, prev=True):
        if r.get(key) is None:
            return None
        txt = f"{label} {_b(r[key])}"
        if prev and r.get(key + "_prev") is not None:
            txt += f" (year ago {_b(r[key + '_prev'])}, {_pct(r.get(key + '_growth'))})"
        return txt

    def pct(label, v):
        return None if v is None else f"{label} {v:.1f}%"

    for r in data["companies"]:
        ids.add(r["ticker"])
        bits = [part("revenue", r, "revenue"), part("net income", r, "net_income"), pct("net margin", r.get("net_margin")),
                part("operating cash flow", r, "ocf"), part("capex", r, "capex"),
                None if r.get("fcf") is None else f"free cash flow {_b(r['fcf'])} (year ago {_b(r.get('fcf_prev'))})",
                pct("capex/revenue", r.get("capex_to_revenue")), pct("capex/operating cash flow", r.get("capex_to_ocf"))]
        note = "" if r.get("in_total", r.get("core")) else ", not in the total"
        lines.append(f"[{r['ticker']}] {r['name']} (calendar quarter {r['quarter']}, fiscal quarter ending {r['period_end']}{note}): "
                     + "; ".join(x for x in bits if x) + ".")
    c = data["combined"]
    bits = [part("revenue", c, "revenue"), part("net income", c, "net_income"), pct("net margin", c.get("net_margin")),
            part("operating cash flow", c, "ocf"), part("capex", c, "capex"),
            None if c.get("fcf") is None else f"free cash flow {_b(c['fcf'])} (year ago {_b(c.get('fcf_prev'))})",
            pct("capex/revenue", c.get("capex_to_revenue"))]
    lines.append(f"[TOTAL] Combined {', '.join(c['members'])}: " + "; ".join(x for x in bits if x) + ".")
    if data.get("missing"):
        lines.append("No quarterly SEC data for: " + ", ".join(data["missing"]) + " (do not mention numbers for them).")
    return "\n".join(lines), ids


def generate_sector_study(api_key: str, lang: str, data: dict, model: str = DEFAULT_MODEL) -> dict:
    context, ids = study_context(data)
    raw = _call_tool(
        api_key,
        model,
        _STUDY_SYSTEM.format(style=STYLE["ar" if lang == "ar" else "en"]),
        "Here are the figures. Write the thread.\n\n" + context,
        STUDY_TOOL,
        max_tokens=3500,
    )
    return {
        "hook": str(raw.get("hook") or "").strip(),
        "what_happening": str(raw.get("what_happening") or "").strip(),
        "numbers": _keep(raw.get("numbers"), ids, 6),
        "reveal": _keep(raw.get("reveal"), ids, 3),
        "standouts": _keep(raw.get("standouts"), ids, 3),
        "takeaway": str(raw.get("takeaway") or "").strip(),
        "model": model,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
    }


# ---------------------------------------------------------------------------
# 2c. Crisis radar - who a current crisis can hurt or help
# ---------------------------------------------------------------------------

from app.services.sectors import SECTOR_KEYS  # noqa: E402

CRISIS_KINDS = ["geopolitical", "energy", "shipping", "policy", "rates", "banking", "health", "trade", "disaster", "other"]

_EXPOSURE = {
    "type": "object",
    "properties": {
        "ticker": {"type": "string", "description": "A ticker from the KNOWN STOCKS list, exactly as written there."},
        "why": {"type": "string", "description": "The chain of effect in one short sentence, e.g. 'tanker rates rise when ships avoid the Red Sea, and Bahri owns crude tankers'."},
        "sector": {"type": "string", "enum": SECTOR_KEYS, "description": "The company's sector."},
    },
    "required": ["ticker", "why", "sector"],
}


def _crisis_tool(past_ids: list[str]) -> dict:
    return {
        "name": "crisis_radar",
        "description": "Group today's headlines into the current crises and show which known stocks they can hurt or help.",
        "input_schema": {
            "type": "object",
            "properties": {
                "events": {
                    "type": "array",
                    "description": "The current crises or market-moving shocks (wars, attacks on shipping, oil or energy shocks, sanctions, tariffs, new laws or votes, bank stress, epidemics, disasters, local Saudi events). At most 6. Empty if there is none.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Short name of the crisis, max 8 words."},
                            "kind": {"type": "string", "enum": CRISIS_KINDS},
                            "scope": {"type": "string", "enum": ["global", "regional", "saudi", "us"]},
                            "summary": {"type": "string", "description": "What is happening, 1-2 short sentences, only from the headlines."},
                            "sources": {"type": "array", "items": {"type": "string"}, "description": "W ids of the headlines about this crisis."},
                            "sectors": {"type": "array", "items": {"type": "string", "enum": SECTOR_KEYS},
                                        "description": "EVERY sector this crisis can reach, directly or through costs, demand, rates or supply chains."},
                            "hurt": {"type": "array", "items": _EXPOSURE, "description": "Known stocks that can be pressured, at most 8, spread across the affected sectors."},
                            "benefit": {"type": "array", "items": _EXPOSURE, "description": "Known stocks that can benefit, at most 8, spread across the affected sectors."},
                            "decision_points": {
                                "type": "array",
                                "description": "What will decide how this develops (a vote, a court ruling, a central-bank meeting, a ceasefire, an earnings report), only if a headline mentions it. At most 3.",
                                "items": {
                                    "type": "object",
                                    "properties": {"text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}},
                                    "required": ["text", "sources"],
                                },
                            },
                            "similar_past": {"type": "string", "enum": past_ids + ["none"], "description": "The most similar past crisis from the list, or none."},
                        },
                        "required": ["title", "kind", "scope", "summary", "sources", "sectors", "hurt", "benefit", "decision_points", "similar_past"],
                    },
                },
            },
            "required": ["events"],
        },
    }


_CRISIS_SYSTEM = """You are Basira's crisis explainer for beginner investors.
Rules:
- The crises and every fact about them come ONLY from the headlines (W1..Wn). Never add events, numbers, dates or names that are not in them.
- You may use general knowledge of what a listed company does and how sectors are linked (e.g. airlines burn jet fuel, tanker owners earn more when routes get longer, health insurers depend on government programs) to explain the chain of effect.
- Pick companies ONLY from the KNOWN STOCKS list. Prefer clear, direct links over vague ones; include Saudi stocks when the link is real.
- Think across ALL sectors (energy, technology, banks, healthcare, consumer, industrials and transport, materials, real estate,
  telecom and media, utilities, economy and rates): for each crisis, name every sector it can reach and give companies from
  each of them, so a reader filtering by one sector still finds the relevant names.
- Describe exposure, not certainty: say "can be pressured" or "can benefit". No predictions of prices, no buy/sell words, no targets, no personal opinions.
- {style}"""


def generate_crisis_radar(api_key: str, lang: str, headlines: list[dict], universe: dict[str, str],
                          past: list[dict], model: str = DEFAULT_MODEL) -> dict:
    ids, lines = set(), []
    for i, item in enumerate(headlines, start=1):
        wid = f"W{i}"
        ids.add(wid)
        d = item["publish_date"].date() if isinstance(item.get("publish_date"), datetime) else item.get("publish_date")
        lines.append(f"[{wid}] {d} | {item.get('source')} | {item.get('headline')}")
    stocks = "\n".join(f"{t} | {n}" for t, n in universe.items())
    past_lines = "\n".join(f"{c['id']}: {c['en']} (started {c['start']})" for c in past)
    raw = _call_tool(
        api_key,
        model,
        _CRISIS_SYSTEM.format(style=STYLE["ar" if lang == "ar" else "en"]),
        "HEADLINES:\n" + "\n".join(lines) + "\n\nKNOWN STOCKS (ticker | name):\n" + stocks
        + "\n\nPAST CRISES:\n" + past_lines,
        _crisis_tool([c["id"] for c in past]),
        max_tokens=5000,
    )
    return clean_radar(raw, ids, set(universe), {c["id"] for c in past})


def clean_radar(raw: dict, valid_ids: set[str], tickers: set[str], past_ids: set[str]) -> dict:
    """Drops crises without a headline, unknown tickers, empty reasons and
    uncited decision points."""
    events = []
    for ev in (raw.get("events") or [])[:6]:
        if not isinstance(ev, dict):
            continue
        sources = [s for s in dict.fromkeys(str(x).strip().upper() for x in ev.get("sources") or []) if s in valid_ids]
        if not sources or not str(ev.get("title", "")).strip():
            continue

        def side(items):
            out, seen = [], set()
            for c in items or []:
                t = str((c or {}).get("ticker", "")).strip().upper()
                if t in tickers and t not in seen and str(c.get("why", "")).strip():
                    seen.add(t)
                    sec = c.get("sector") if c.get("sector") in SECTOR_KEYS else "macro"
                    out.append({"ticker": t, "why": c["why"].strip(), "sector": sec})
            return out[:8]

        points = []
        for dp in (ev.get("decision_points") or [])[:3]:
            src = [s for s in (str(x).strip().upper() for x in (dp or {}).get("sources") or []) if s in valid_ids]
            if src and str(dp.get("text", "")).strip():
                points.append({"text": dp["text"].strip(), "sources": src})
        hurt, benefit = side(ev.get("hurt")), side(ev.get("benefit"))
        benefit = [c for c in benefit if c["ticker"] not in {h["ticker"] for h in hurt}]
        sector_list = [x for x in dict.fromkeys(ev.get("sectors") or []) if x in SECTOR_KEYS]
        for c in hurt + benefit:  # a company's sector is always one of the event's sectors
            if c["sector"] not in sector_list:
                sector_list.append(c["sector"])
        events.append({
            "sectors": sector_list,
            "title": ev["title"].strip(),
            "kind": ev.get("kind") if ev.get("kind") in CRISIS_KINDS else "other",
            "scope": ev.get("scope") if ev.get("scope") in ("global", "regional", "saudi", "us") else "global",
            "summary": str(ev.get("summary") or "").strip(),
            "sources": sources,
            "hurt": hurt,
            "benefit": benefit,
            "decision_points": points,
            "similar_past": ev.get("similar_past") if ev.get("similar_past") in past_ids else None,
        })
    return {"events": events, "generated_at": datetime.utcnow().isoformat(timespec="seconds")}


# ---------------------------------------------------------------------------
# 2d. Experimental advisor (admin-only lab) - an opinion that is tracked
# ---------------------------------------------------------------------------

ADVISOR_TOOL = {
    "name": "advisor_call",
    "description": "Give an experimental investment opinion on this stock for the given horizon, with reasons.",
    "input_schema": {
        "type": "object",
        "properties": {
            "stance": {"type": "string", "enum": ["buy", "hold", "avoid"], "description": "buy = attractive now; hold = wait / no clear edge; avoid = risks outweigh the value."},
            "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
            "summary": {"type": "string", "description": "The opinion in 2 short sentences."},
            "reasons": _points("The main reasons for the opinion, strongest first.", 4),
            "risks": _points("What could make this opinion wrong.", 3),
            "change_mind": {"type": "string", "description": "One sentence: what would change this opinion (a number, an event, a price level vs fair value)."},
            "lens_views": {
                "type": "array",
                "description": "For each investor lens (LG Graham, LB Buffett, LL Lynch, LT Templeton): how that investor's METHOD would see this stock and why, using the check results. Teach the method; never say the investor owns or bought this stock.",
                "items": {
                    "type": "object",
                    "properties": {
                        "lens": {"type": "string", "enum": ["graham", "buffett", "lynch", "templeton"]},
                        "view": {"type": "string", "description": "1-2 short sentences."},
                        "sources": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["lens", "view", "sources"],
                },
            },
        },
        "required": ["stance", "confidence", "summary", "reasons", "risks", "change_mind", "lens_views"],
    },
}

_ADVISOR_SYSTEM = """You are the experimental advisor of Basira, a graduation project. An admin asks for your opinion
to TEST how well an AI opinion performs; every call is stored and later scored against the real price.
Rules:
- Base the opinion ONLY on the data provided and cite the IDs (F, H, V, P, N1.., W1..) behind every reason and risk.
- Weigh value (price vs the fair-value range V), financial strength (F), news and world events, and the horizon.
- Think like the great investors through their published METHODS, given as lens results (LG Graham, LB Buffett,
  LL Lynch, LT Templeton): explain when, how and why each method would buy or pass on this stock. Never claim
  that an investor owns, bought or recommends this stock, and never tell the reader to copy anyone.
- Say "hold" when the data gives no clear edge, and use low confidence when data is missing.
- No price targets and no promises of returns.
- {style}"""


def generate_advice(api_key: str, lang: str, context: str, valid_ids: set[str], horizon_months: int,
                    model: str = DEFAULT_MODEL) -> dict:
    raw = _call_tool(
        api_key,
        model,
        _ADVISOR_SYSTEM.format(style=STYLE["ar" if lang == "ar" else "en"]),
        f"Horizon: {horizon_months} months.\n\n" + context,
        ADVISOR_TOOL,
        max_tokens=2500,
    )
    reasons = _keep(raw.get("reasons"), valid_ids, 4)
    if not reasons:
        raise AIError("The AI opinion had no reasons backed by Basira's data, so it was not saved.")
    lens_ids = {"graham": "LG", "buffett": "LB", "lynch": "LL", "templeton": "LT"}
    views, seen = [], set()
    for v in raw.get("lens_views") or []:
        key = (v or {}).get("lens")
        src = [x for x in (str(y).strip().upper() for y in v.get("sources") or []) if x in valid_ids] if key in lens_ids else []
        if key in lens_ids and key not in seen and lens_ids[key] in src and str(v.get("view", "")).strip():
            seen.add(key)
            views.append({"lens": key, "view": v["view"].strip(), "sources": src})
    return {
        "lens_views": views,
        "stance": raw.get("stance") if raw.get("stance") in ("buy", "hold", "avoid") else "hold",
        "confidence": raw.get("confidence") if raw.get("confidence") in ("low", "medium", "high") else "low",
        "summary": str(raw.get("summary") or "").strip(),
        "reasons": reasons,
        "risks": _keep(raw.get("risks"), valid_ids, 3),
        "change_mind": str(raw.get("change_mind") or "").strip(),
        "model": model,
    }


# ---------------------------------------------------------------------------
# 3. Sentiment for Arabic headlines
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


def tag_sectors(api_key: str, headlines: list[str], keys: list[str], model: str = FAST_MODEL) -> dict[int, list[str]]:
    """{index: [sector keys]} for world headlines. Unknown keys are dropped."""
    if not headlines:
        return {}
    tool = {
        "name": "tag_sectors",
        "description": "Tag each headline with the market sectors it affects.",
        "input_schema": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "integer"},
                            "sectors": {"type": "array", "items": {"type": "string", "enum": keys}},
                        },
                        "required": ["id", "sectors"],
                    },
                }
            },
            "required": ["items"],
        },
    }
    numbered = "\n".join(f"{i}. {h}" for i, h in enumerate(headlines))
    raw = _call_tool(
        api_key,
        model,
        "You tag business and world news headlines (Arabic or English) with the market sectors they can affect. "
        "Use 1-3 sectors per headline. 'macro' = the whole economy or market (rates, inflation, jobs, indices, trade policy). "
        "Tag a sector only when the headline clearly concerns it. "
        "Return an EMPTY list for a headline that is not about business, the economy, markets or an event that can "
        "move them: sport, entertainment, celebrities, lifestyle, weather, personal-finance advice columns and shopping deals.",
        f"Sectors: {', '.join(keys)}\nHeadlines:\n{numbered}",
        tool,
        max_tokens=4000,
    )
    out: dict[int, list[str]] = {}
    for item in raw.get("items") or []:
        try:
            idx = int(item["id"])
        except (KeyError, TypeError, ValueError):
            continue
        tags = [t for t in dict.fromkeys(item.get("sectors") or []) if t in keys][:3]
        if 0 <= idx < len(headlines):
            out[idx] = tags  # an empty list means "not market news"
    return out


def dumps(value) -> str:  # small helper for logging/debugging
    return json.dumps(value, ensure_ascii=False, default=str)
