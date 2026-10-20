from app.services.wikidata_client import pick_ceo


def _row(company, exchange, ceo, label, start=None, rank="NormalRank", label_ar=None):
    row = {
        "company": {"value": f"http://www.wikidata.org/entity/{company}"},
        "exchangeLabel": {"value": exchange},
        "ceo": {"value": f"http://www.wikidata.org/entity/{ceo}"},
        "ceoLabel": {"value": label},
        "rank": {"value": f"http://wikiba.se/ontology#{rank}"},
    }
    if start:
        row["start"] = {"value": start}
    if label_ar:
        row["ceoLabelAr"] = {"value": label_ar}
    return row


def test_picks_listing_on_right_exchange_and_latest_ceo():
    rows = [
        _row("Q1", "Tokyo Stock Exchange", "Q9", "Someone Else"),
        _row("Q2", "Saudi Exchange", "Q5", "Old CEO", "2010-01-01T00:00:00Z"),
        _row("Q2", "Saudi Exchange", "Q6", "Amin H. Nasser", "2015-09-01T00:00:00Z", label_ar="أمين الناصر"),
    ]
    ceo = pick_ceo(rows, "Tadawul")
    assert ceo["name"] == "Amin H. Nasser" and ceo["since"] == "2015"
    assert ceo["name_ar"] == "أمين الناصر"
    assert ceo["company_url"] == "https://www.wikidata.org/wiki/Q2"


def test_preferred_rank_wins_and_none_when_no_match():
    rows = [
        _row("Q3", "Nasdaq", "Q7", "A", "2020-01-01T00:00:00Z"),
        _row("Q3", "Nasdaq", "Q8", "B", "2011-01-01T00:00:00Z", rank="PreferredRank"),
    ]
    assert pick_ceo(rows, "US")["name"] == "B"
    assert pick_ceo(rows, "Tadawul") is None
