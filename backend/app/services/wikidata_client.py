"""Who runs the company? Looked up on Wikidata (free, no API key), the
structured database behind Wikipedia.

We find the company by its stock ticker (property P249 "ticker symbol",
recorded as a qualifier on P414 "stock exchange"), then read P169 "chief
executive officer", keeping only a CEO statement without an end date. The
company's Wikidata page is kept as the source link so the user can check it.
None of the market-data providers we use report the CEO, which is why this
is a separate source.
"""

from __future__ import annotations

import httpx

SPARQL_URL = "https://query.wikidata.org/sparql"
HEADERS = {
    "Accept": "application/sparql-results+json",
    # Wikimedia asks every client to identify itself.
    "User-Agent": "BasiraStudentProject/1.0 (IMSIU graduation project; educational use)",
}

_QUERY = """
SELECT ?company ?companyLabel ?exchangeLabel ?ceo ?ceoLabel ?ceoLabelAr ?start ?rank WHERE {
  ?company p:P414 ?listing .
  ?listing pq:P249 "%(ticker)s" ; ps:P414 ?exchange .
  OPTIONAL {
    ?company p:P169 ?ceoStatement .
    ?ceoStatement ps:P169 ?ceo ; wikibase:rank ?rank .
    FILTER NOT EXISTS { ?ceoStatement pq:P582 ?end }
    FILTER (?rank != wikibase:DeprecatedRank)
    OPTIONAL { ?ceoStatement pq:P580 ?start }
    OPTIONAL { ?ceo rdfs:label ?ceoLabelAr FILTER (LANG(?ceoLabelAr) = "ar") }
  }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
LIMIT 40
"""

# Words that identify the exchange in Wikidata's English label.
_EXCHANGE_HINTS = {
    "Tadawul": ("saudi", "tadawul"),
    "US": ("nasdaq", "new york stock exchange", "nyse", "american stock exchange"),
}


class WikidataError(Exception):
    pass


def get_ceo(ticker: str) -> dict | None:
    """'AAPL' or '2222.SR' -> {name, name_ar, since, company_url} or None."""
    is_saudi = ticker.upper().endswith(".SR")
    symbol = ticker.split(".")[0].upper()
    try:
        response = httpx.get(
            SPARQL_URL, params={"query": _QUERY % {"ticker": symbol}}, headers=HEADERS, timeout=20.0
        )
        response.raise_for_status()
        rows = response.json()["results"]["bindings"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise WikidataError(f"Wikidata lookup failed: {exc}") from exc
    return pick_ceo(rows, "Tadawul" if is_saudi else "US")


def pick_ceo(rows: list[dict], market: str) -> dict | None:
    """Pure selection logic (unit-tested): keep rows listed on the right
    exchange, prefer the "preferred" rank, then the most recent start date."""
    hints = _EXCHANGE_HINTS[market]

    def val(row: dict, key: str) -> str | None:
        return (row.get(key) or {}).get("value")

    candidates = [
        row for row in rows
        if val(row, "ceo") and any(h in (val(row, "exchangeLabel") or "").lower() for h in hints)
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda r: (
            (val(r, "rank") or "").endswith("PreferredRank"),
            val(r, "start") or "",
        ),
        reverse=True,
    )
    best = candidates[0]
    name = val(best, "ceoLabel")
    # The label service falls back to the bare Q-id when there's no English label.
    if not name or (name.startswith("Q") and name[1:].isdigit()):
        name = val(best, "ceoLabelAr")
    if not name:
        return None
    start = val(best, "start")
    return {
        "name": name,
        "name_ar": val(best, "ceoLabelAr"),
        "since": start[:4] if start else None,
        "company_url": (val(best, "company") or "").replace("http://www.wikidata.org/entity/", "https://www.wikidata.org/wiki/"),
    }
