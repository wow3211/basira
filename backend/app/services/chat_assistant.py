"""Basira assistant: a chat that answers from Basira's own data.

How one question is answered (an "agent loop" with tool use):
1. The question and the recent conversation are sent to Claude together with
   a short guide to the site and four tools:
   - find_stocks(query)  -> which stored stocks match a name or ticker
   - get_stock(ticker)   -> everything Basira has stored about one stock
   - get_world_news()    -> the latest world and economy headlines
   - reply(text, sources) -> the final answer
2. When Claude calls a data tool, the server runs it on the database and sends
   the result back; Claude may call several tools before it replies.
3. Every fact in a tool result has an ID (e.g. AAPL:F = Apple's financial
   statement, AAPL:N2 = its second news article, W3 = a world headline). The
   reply must list the IDs it used. IDs that were never returned by a tool are
   removed, so a source shown under an answer always points to real data.

The assistant reads only stored data: it never fetches a new stock from the
data providers (that would use the shared daily quota), and it never gives
buy or sell advice. Conversations are not stored on the server.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import false, func, or_
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.company_insight import CompanyInsight
from app.services import ai_analyst, market_service, sahmk_client, symbol_lookup
from app.services.ai_analyst import AIError, STYLE, _post, _strict

MODEL = ai_analyst.FAST_MODEL  # fast and low cost; every answer is grounded in tool results
MAX_STEPS = 5  # tool rounds per question
MAX_HISTORY = 10  # earlier messages sent along for context
MAX_CHARS = 1000  # longest question accepted

SITE_GUIDE = """Basira pages (for questions about how to use the site):
- Home: the AI brief "What is happening in the world", world news by sector, news for the sectors of the user's
  watchlist, and the sector study that compares companies on their official SEC filings.
- Analysis dashboard: search a stock by name or ticker (US or Saudi), see the price chart, the investment thesis
  card (strengths and risks, each linked to its evidence), the fair-value range, the financial statements, three
  ratios with Low/Medium/High risk labels, key share figures (P/E, EPS, dividends) and the company news. The "?"
  next to a term explains it. The refresh button loads the latest data from the provider.
- Watchlist: saved stocks with their last closing price, and news for their industries.
- Crisis radar: current world crises, the companies they may pressure or help, and how those stocks moved in a
  similar past crisis.
- Investor school: the methods of Graham, Buffett, Lynch and Templeton, and a check of how many of their criteria
  a stored stock meets.
Prices are daily closing prices, not live quotes."""

_SYSTEM = """You are the Basira assistant, a friendly guide for beginner investors on an educational stock-analysis site.
You can: explain financial terms and concepts simply, explain how to use Basira, and answer questions about stocks
using ONLY the data returned by your tools.

Rules:
- For anything about a specific company, its numbers, news or price: call find_stocks and/or get_stock first, and
  use only what they return. Never use outside knowledge for company facts, numbers or recent events.
- If a stock is not in Basira yet, say so and suggest opening it in the analysis dashboard, which loads it.
- Cite every fact from a tool with its ID in `sources` (e.g. AAPL:F, AAPL:N2, W3). Concept explanations need no source.
- Never tell the user to buy, sell or hold, never give price targets or predictions, and never say a stock is a good
  or bad investment. If asked, explain kindly that Basira does not give advice, then show what the data says and
  point to the thesis card, the fair-value range or the investor school so the user can judge.
- Keep answers short: at most about 8 short lines. Use simple words and explain any term you use.
- Answer in the user's language. {style}
- When you are done, call the `reply` tool exactly once with your final answer.
{page}
{guide}"""

TOOLS = [
    {
        "name": "find_stocks",
        "description": "Find stocks stored in Basira by company name (English or Arabic) or ticker.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "get_stock",
        "description": "Everything Basira has stored about one stock: profile, latest price, financial statement, "
                       "ratios with risk labels, fair-value range, price history and recent news. Each item has an ID to cite.",
        "input_schema": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]},
    },
    {
        "name": "get_world_news",
        "description": "The latest world and economy headlines stored in Basira, each with an ID (W1, W2, ...).",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "reply",
        "description": "Give the final answer to the user.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The answer, plain text, short lines."},
                "sources": {"type": "array", "items": {"type": "string"},
                            "description": "IDs of the tool items the answer relies on; empty for concept explanations."},
            },
            "required": ["text", "sources"],
        },
    },
]


class ChatError(Exception):
    pass


# ----------------------------------------------------------------- the data tools
def _find_stocks(db: Session, query: str) -> tuple[str, dict]:
    q = (query or "").strip()[:80]
    if not q:
        return "No query given.", {}
    tickers = {c["ticker"] for c in symbol_lookup.lookup(q)}
    rows = (
        db.query(Asset)
        .filter(or_(Asset.ticker.in_(tickers) if tickers else false(),
                    func.lower(Asset.ticker) == q.lower(),
                    func.lower(Asset.ticker) == sahmk_client.canonical_ticker(q).lower(),
                    Asset.asset_name.ilike(f"%{q}%")))
        .limit(8)
        .all()
    )
    if not rows:
        known = ", ".join(sorted(tickers)) or "none"
        return (f"No stored stock matches '{q}'. Known tickers for this name: {known}. "
                "The user can open it in the analysis dashboard to load it."), {}
    lines = [f"{a.ticker} | {a.asset_name} | sector: {a.sector or 'n/a'} | exchange: {a.exchange or 'n/a'}" for a in rows]
    return "Stored stocks:\n" + "\n".join(lines), {}


def _get_stock(db: Session, ticker: str) -> tuple[str, dict]:
    from app.services.brief_service import _context

    code = sahmk_client.canonical_ticker((ticker or "").strip())
    asset = db.query(Asset).filter(Asset.ticker == code).first()
    if asset is None:
        return f"'{ticker}' is not stored in Basira. The user can open it in the analysis dashboard to load it.", {}
    insight = db.query(CompanyInsight).filter(CompanyInsight.asset_id == asset.id).first() or CompanyInsight(asset_id=asset.id)
    context, valid_ids, sources = _context(db, asset, insight, include_world=False)
    t = asset.ticker
    for sid in sorted(valid_ids, key=len, reverse=True):  # N10 before N1
        context = context.replace(f"[{sid}]", f"[{t}:{sid}]")
    out = {}
    for sid in valid_ids:
        src = dict(sources.get(sid) or {"type": "data"})
        src.update({"ticker": t, "item": sid})
        if not src.get("url"):
            src["page"] = f"/dashboard?ticker={t}"
        out[f"{t}:{sid}"] = src
    return context, out


def _get_world_news(db: Session, lang: str) -> tuple[str, dict]:
    try:
        market_service.refresh_world_news(db)
    except Exception:  # noqa: BLE001 - stored headlines are still usable
        pass
    items = market_service.latest_world_news(db, prefer=lang, limit=15)
    if not items:
        return "No recent world headlines are stored.", {}
    sources = market_service.sources_for(items)
    lines = [f"[{wid}] {s['date']} | {s['source']} | {s['headline']}" for wid, s in sources.items()]
    return "\n".join(lines), sources


# ----------------------------------------------------------------- the loop
def _clean_history(history: list[dict]) -> list[dict]:
    """Only plain user/assistant text, newest MAX_HISTORY, starting with a user turn."""
    msgs = []
    for m in (history or [])[-MAX_HISTORY:]:
        role, text = m.get("role"), str(m.get("content") or "").strip()[:2000]
        if role in ("user", "assistant") and text:
            if msgs and msgs[-1]["role"] == role:
                msgs[-1]["content"] += "\n" + text
            else:
                msgs.append({"role": role, "content": text})
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


def answer(db: Session, api_key: str, question: str, history: list[dict] | None = None, lang: str = "ar",
           page_ticker: str | None = None, model: str = MODEL) -> dict:
    question = (question or "").strip()
    if not question:
        raise ChatError("Empty question")
    if len(question) > MAX_CHARS:
        raise ChatError(f"The question is too long (maximum {MAX_CHARS} characters).")
    lang = "en" if lang == "en" else "ar"
    page = f"The user is now looking at the stock {page_ticker} in the analysis dashboard." if page_ticker else ""
    system = _SYSTEM.format(style=STYLE[lang], page=page, guide=SITE_GUIDE)
    messages = _clean_history(history or []) + [{"role": "user", "content": question}]
    if len(messages) > 1 and messages[-2]["role"] == "user":  # history ended on a user turn
        messages[-2:] = [{"role": "user", "content": messages[-2]["content"] + "\n" + question}]
    tools = [{**t, "strict": True, "input_schema": _strict(t["input_schema"])} for t in TOOLS]

    seen: dict[str, dict] = {}  # every source ID a tool returned in this answer
    used: list[str] = []
    for _step in range(MAX_STEPS):
        data = _post(api_key, {"model": model, "max_tokens": 1500, "system": system, "messages": messages,
                               "tools": tools, "tool_choice": {"type": "auto"}})
        blocks = data.get("content") or []
        calls = [b for b in blocks if b.get("type") == "tool_use"]
        final = next((b for b in calls if b.get("name") == "reply"), None)
        if final is not None:
            inp = final.get("input") or {}
            return _result(str(inp.get("text") or "").strip(), inp.get("sources") or [], seen, used)
        if not calls:  # plain text answer without the reply tool
            text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
            return _result(text, [], seen, used)
        results = []
        for call in calls:
            name, args = call.get("name"), call.get("input") or {}
            used.append(name)
            if name == "find_stocks":
                text, src = _find_stocks(db, args.get("query", ""))
            elif name == "get_stock":
                text, src = _get_stock(db, args.get("ticker", ""))
            elif name == "get_world_news":
                text, src = _get_world_news(db, lang)
            else:
                text, src = f"Unknown tool {name}.", {}
            seen.update(src)
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": text[:12000]})
        messages = messages + [{"role": "assistant", "content": blocks}, {"role": "user", "content": results}]
    raise AIError("The assistant could not finish the answer. Please ask in a simpler way.")


def _result(text: str, cited: list, seen: dict, used: list[str]) -> dict:
    if not text:
        raise AIError("The assistant returned an empty answer.")
    ids = [s.strip() for s in cited if isinstance(s, str)]
    ids = [s for s in dict.fromkeys(ids) if s in seen]  # drop IDs no tool returned
    text = re.sub(r"\s*\[(?:[A-Z0-9.]+:)?[A-Z]\d*\]", "", text)  # inline [ID] marks are shown as chips instead
    return {
        "answer": text,
        "sources": [{"id": s, **seen[s]} for s in ids],
        "grounded": bool(ids),
        "tools": used,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
    }
