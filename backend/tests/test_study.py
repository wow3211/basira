"""Sector study: SEC quarters, calculations, endpoint and AI thread."""
from app.services import ai_analyst, sec_client, sector_study
from tests.test_assets import _register_and_login
from tests.test_market import _admin_with_key


def _fact(start, end, val, form="10-Q", filed="2026-01-01"):
    return {"start": start, "end": end, "val": val, "form": form, "filed": filed}


def test_quarters_from_year_to_date_cash_flow():
    facts = [
        _fact("2025-01-01", "2025-03-31", 10),
        _fact("2025-01-01", "2025-06-30", 25),
        _fact("2025-01-01", "2025-09-30", 45),
        _fact("2025-01-01", "2025-12-31", 70, form="10-K"),
        _fact("2025-07-01", "2025-09-30", 21, filed="2025-10-30"),  # reported directly: wins over the derived 20
        {"end": "2025-09-30", "val": 5, "form": "10-Q"},  # an instant fact (no start) is ignored
    ]
    q = sec_client.quarterly(facts)
    assert {k: v["val"] for k, v in q.items()} == {"2025-03-31": 10, "2025-06-30": 15, "2025-09-30": 21, "2025-12-31": 25}
    assert q["2025-12-31"]["derived"] is True and q["2025-09-30"]["derived"] is False


def test_restated_value_uses_latest_filing():
    facts = [_fact("2025-07-01", "2025-09-30", 100, filed="2025-10-30"), _fact("2025-07-01", "2025-09-30", 90, filed="2026-10-30")]
    assert sec_client.quarterly(facts)["2025-09-30"]["val"] == 90


def test_calendar_quarter_for_odd_fiscal_years():
    assert sec_client.calendar_quarter("2026-08-31") == "2026Q3"  # Oracle
    assert sec_client.calendar_quarter("2026-09-27") == "2026Q3"  # Apple
    assert sec_client.calendar_quarter("2026-03-31") == "2026Q1"
    assert sec_client.calendar_quarter("2026-01-03") == "2025Q4"


def _series():
    B = 1e9

    def s(rev, rev0, ocf, ocf0, capex, capex0, end="2026-09-30"):
        mk = lambda now, before: {"2026Q3": {"val": now * B, "end": end}, "2025Q3": {"val": before * B, "end": "2025-09-30"}}
        return {"revenue": mk(rev, rev0), "ocf": mk(ocf, ocf0), "capex": mk(capex, capex0), "_tags": {}}

    return {
        "AMZN": s(201.9, 180.2, 40, 35, 60, 30),
        "MSFT": s(92.3, 77.6, 50, 45, 40, 20),
        "GOOGL": s(127.6, 102.1, 45, 40, 55, 25),
        "META": s(64.6, 51.3, 40, 38, 46, 22),
        "ORCL": s(16.0, 14.9, 5, 6, 16.9, 8, end="2026-08-31"),
        "AAPL": s(100.0, 95.0, 30, 28, 2.1, 2.0, end="2026-09-27"),
    }


def test_compute_combined_and_ratios():
    data = sector_study.compute("ai_giants", _series())
    c = data["combined"]
    assert data["quarter"] == "2026Q3" and c["members"] == ["AMZN", "MSFT", "GOOGL", "META"]
    assert round(c["ocf"] / 1e9, 1) == 175.0 and round(c["capex"] / 1e9, 1) == 201.0
    assert round(c["fcf"] / 1e9, 1) == -26.0 and round(c["fcf_prev"] / 1e9, 1) == 61.0
    assert round(c["capex_growth"], 1) == 107.2 and round(c["ocf_growth"], 1) == 10.8
    orcl = next(r for r in data["companies"] if r["ticker"] == "ORCL")
    assert orcl["core"] is False and round(orcl["capex_to_revenue"], 1) == 105.6


def test_quarter_waits_until_all_core_companies_reported():
    series = _series()
    series["META"]["ocf"].pop("2026Q3")  # Meta has not filed yet
    series["META"]["ocf"]["2024Q3"] = {"val": 1e9, "end": "2024-09-30"}
    for t in ("AMZN", "MSFT", "GOOGL", "META"):
        for k in ("revenue", "ocf", "capex"):
            series[t][k].setdefault("2024Q3", {"val": 1e9, "end": "2024-09-30"})
    assert sector_study.compute("ai_giants", series)["quarter"] == "2025Q3"


def test_endpoint_numbers_without_ai_key(client, monkeypatch):
    monkeypatch.setattr(sector_study, "fetch_series", lambda g: _series())
    headers = {"Authorization": f"Bearer {_register_and_login(client, 's1@example.com')}"}
    body = client.get("/api/market/study", headers=headers).json()
    assert body["available"] is False and body["brief"] is None
    assert body["data"]["quarter"] == "2026Q3" and len(body["data"]["companies"]) == 6
    assert client.get("/api/market/study?group=nope", headers=headers).status_code == 404


def test_endpoint_reports_sec_failure(client, monkeypatch):
    def boom(g):
        raise sec_client.SecError("SEC EDGAR returned an error (403)")

    monkeypatch.setattr(sector_study, "fetch_series", boom)
    headers = {"Authorization": f"Bearer {_register_and_login(client, 's2@example.com')}"}
    body = client.get("/api/market/study", headers=headers).json()
    assert body["data"] is None and "403" in body["error"]


def test_ai_thread_keeps_only_cited_points_and_is_cached(client, monkeypatch):
    monkeypatch.setattr(sector_study, "fetch_series", lambda g: _series())
    headers = _admin_with_key(client, monkeypatch, "s3@example.com")
    calls = []

    def fake_call(api_key, model, system, user, tool, max_tokens):
        calls.append(user)
        assert tool["name"] == "sector_study" and "[TOTAL]" in user and "[ORCL]" in user
        return {
            "hook": "هل قطاع الذكاء الاصطناعي جالس على قنبلة موقوتة؟",
            "what_happening": "نمو قوي بالإيرادات لكن الكاش يختفي.",
            "numbers": [{"title": "أمازون", "text": "الإيرادات 201.9 مليار", "sources": ["AMZN"]},
                        {"title": "بلا مصدر", "text": "رقم من برّا", "sources": ["XYZ"]}],
            "reveal": [{"title": "الإنفاق", "text": "الإنفاق نما 107% والتدفق 10.8% بس", "sources": ["TOTAL"]}],
            "standouts": [{"title": "أوراكل", "text": "تنفق أكثر من إيراداتها", "sources": ["ORCL"]}],
            "takeaway": "الخلاصة",
        }

    monkeypatch.setattr(ai_analyst, "_call_tool", fake_call)
    body = client.get("/api/market/study?lang=ar", headers=headers).json()
    brief = body["brief"]
    assert body["cached"] is False and [p["sources"] for p in brief["numbers"]] == [["AMZN"]]
    assert brief["sources"]["ORCL"]["url"].startswith("https://www.sec.gov/") and "TOTAL" in brief["sources"]
    again = client.get("/api/market/study?lang=ar", headers=headers).json()
    assert again["cached"] is True and len(calls) == 1
