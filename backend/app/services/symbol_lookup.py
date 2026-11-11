"""Turns what a person types ("apple", "tesla", "ابل", "S&P 500") into
ticker candidates, so users don't need to know ticker symbols.

Local lookup first (no API quota used): a curated list of well-known US
stocks/ETFs with common English and Arabic spellings. Anything not found
here falls back to Alpha Vantage's SYMBOL_SEARCH in the route.
"""

from __future__ import annotations

import re

# (ticker, display name, extra aliases - lowercase, Arabic and English)
_COMPANIES: list[tuple[str, str, tuple[str, ...]]] = [
    ("AAPL", "Apple Inc", ("apple", "ابل", "أبل", "ايفون", "iphone")),
    ("MSFT", "Microsoft Corporation", ("microsoft", "مايكروسوفت", "ميكروسوفت")),
    ("GOOGL", "Alphabet Inc (Google)", ("google", "alphabet", "قوقل", "جوجل", "غوغل")),
    ("GOOG", "Alphabet Inc Class C", ("google c",)),
    ("AMZN", "Amazon.com Inc", ("amazon", "امازون", "أمازون")),
    ("META", "Meta Platforms", ("meta", "facebook", "فيسبوك", "ميتا", "instagram", "whatsapp")),
    ("TSLA", "Tesla Inc", ("tesla", "تسلا", "تيسلا")),
    ("NVDA", "NVIDIA Corporation", ("nvidia", "انفيديا", "نفيديا")),
    ("NFLX", "Netflix Inc", ("netflix", "نتفليكس")),
    ("AMD", "Advanced Micro Devices", ("amd", "ايه ام دي")),
    ("INTC", "Intel Corporation", ("intel", "انتل", "إنتل")),
    ("ORCL", "Oracle Corporation", ("oracle", "اوراكل", "أوراكل")),
    ("IBM", "IBM", ("ibm", "ايه بي ام", "آي بي إم")),
    ("CRM", "Salesforce Inc", ("salesforce", "سيلزفورس")),
    ("ADBE", "Adobe Inc", ("adobe", "ادوبي", "أدوبي")),
    ("CSCO", "Cisco Systems", ("cisco", "سيسكو")),
    ("QCOM", "Qualcomm", ("qualcomm", "كوالكوم")),
    ("AVGO", "Broadcom Inc", ("broadcom", "برودكوم")),
    ("TXN", "Texas Instruments", ("texas instruments",)),
    ("UBER", "Uber Technologies", ("uber", "اوبر", "أوبر")),
    ("ABNB", "Airbnb Inc", ("airbnb", "ايربنب")),
    ("SPOT", "Spotify Technology", ("spotify", "سبوتيفاي")),
    ("SNAP", "Snap Inc", ("snap", "snapchat", "سناب", "سناب شات")),
    ("PINS", "Pinterest", ("pinterest", "بنترست")),
    ("SHOP", "Shopify Inc", ("shopify", "شوبيفاي")),
    ("PYPL", "PayPal Holdings", ("paypal", "باي بال", "بيبال")),
    ("SQ", "Block Inc (Square)", ("block", "square")),
    ("COIN", "Coinbase Global", ("coinbase", "كوينبيس")),
    ("PLTR", "Palantir Technologies", ("palantir", "بالانتير")),
    ("SNOW", "Snowflake Inc", ("snowflake",)),
    ("ZM", "Zoom Video Communications", ("zoom", "زووم")),
    ("DIS", "The Walt Disney Company", ("disney", "ديزني")),
    ("WMT", "Walmart Inc", ("walmart", "وول مارت", "والمارت")),
    ("TGT", "Target Corporation", ("target", "تارجت")),
    ("COST", "Costco Wholesale", ("costco", "كوستكو")),
    ("HD", "The Home Depot", ("home depot", "هوم ديبوت")),
    ("NKE", "Nike Inc", ("nike", "نايك", "نايكي")),
    ("SBUX", "Starbucks Corporation", ("starbucks", "ستاربكس")),
    ("MCD", "McDonald's Corporation", ("mcdonalds", "mcdonald's", "ماكدونالدز", "ماك")),
    ("KO", "The Coca-Cola Company", ("coca cola", "coca-cola", "coke", "كوكاكولا", "كوكا كولا")),
    ("PEP", "PepsiCo Inc", ("pepsi", "pepsico", "بيبسي")),
    ("PG", "Procter & Gamble", ("procter", "procter & gamble")),
    ("JNJ", "Johnson & Johnson", ("johnson", "جونسون")),
    ("PFE", "Pfizer Inc", ("pfizer", "فايزر")),
    ("MRNA", "Moderna Inc", ("moderna", "موديرنا")),
    ("LLY", "Eli Lilly and Company", ("lilly", "eli lilly", "ايلي ليلي")),
    ("UNH", "UnitedHealth Group", ("unitedhealth", "united health")),
    ("ABBV", "AbbVie Inc", ("abbvie",)),
    ("MRK", "Merck & Co", ("merck",)),
    ("JPM", "JPMorgan Chase & Co", ("jpmorgan", "jp morgan", "chase", "جي بي مورغان")),
    ("BAC", "Bank of America", ("bank of america", "بنك اوف امريكا")),
    ("WFC", "Wells Fargo", ("wells fargo",)),
    ("C", "Citigroup Inc", ("citigroup", "citi", "سيتي")),
    ("GS", "Goldman Sachs", ("goldman", "goldman sachs", "جولدمان")),
    ("MS", "Morgan Stanley", ("morgan stanley", "مورغان ستانلي")),
    ("V", "Visa Inc", ("visa", "فيزا")),
    ("MA", "Mastercard Inc", ("mastercard", "ماستركارد", "ماستر كارد")),
    ("AXP", "American Express", ("american express", "amex", "امريكان اكسبريس")),
    ("BRK.B", "Berkshire Hathaway", ("berkshire", "berkshire hathaway", "بيركشاير", "buffett")),
    ("CNC", "Centene Corporation", ("centene", "سنتين", "سنتيني")),
    ("HUM", "Humana Inc", ("humana", "هيومانا")),
    ("ELV", "Elevance Health", ("elevance", "anthem")),
    ("MOH", "Molina Healthcare", ("molina", "مولينا")),
    ("BAX", "Baxter International", ("baxter", "باكستر")),
    ("ZBH", "Zimmer Biomet", ("zimmer", "zimmer biomet")),
    ("COO", "The Cooper Companies", ("cooper companies", "كوبر")),
    ("DAL", "Delta Air Lines", ("delta", "delta air lines", "دلتا")),
    ("UAL", "United Airlines Holdings", ("united airlines", "يونايتد ايرلاينز")),
    ("RTX", "RTX Corporation (Raytheon)", ("raytheon", "rtx", "رايثيون")),
    ("NOC", "Northrop Grumman", ("northrop", "northrop grumman", "نورثروب")),
    ("FRO", "Frontline plc (oil tankers)", ("frontline", "فرونت لاين")),
    ("XOM", "Exxon Mobil", ("exxon", "exxon mobil", "اكسون", "اكسون موبيل")),
    ("CVX", "Chevron Corporation", ("chevron", "شيفرون")),
    ("COP", "ConocoPhillips", ("conocophillips",)),
    ("BA", "The Boeing Company", ("boeing", "بوينج", "بوينغ")),
    ("LMT", "Lockheed Martin", ("lockheed", "lockheed martin", "لوكهيد")),
    ("GE", "General Electric", ("general electric", "جنرال الكتريك")),
    ("F", "Ford Motor Company", ("ford", "فورد")),
    ("GM", "General Motors", ("general motors", "جنرال موتورز")),
    ("RIVN", "Rivian Automotive", ("rivian", "ريفيان")),
    ("LCID", "Lucid Group", ("lucid", "لوسيد")),
    ("TM", "Toyota Motor Corporation", ("toyota", "تويوتا")),
    ("T", "AT&T Inc", ("at&t", "att")),
    ("VZ", "Verizon Communications", ("verizon", "فيرايزون")),
    ("CMCSA", "Comcast Corporation", ("comcast",)),
    ("BABA", "Alibaba Group", ("alibaba", "علي بابا", "على بابا")),
    ("JD", "JD.com", ("jd", "jd.com")),
    ("PDD", "PDD Holdings (Temu)", ("pdd", "temu", "تيمو")),
    ("TSM", "Taiwan Semiconductor (TSMC)", ("tsmc", "taiwan semiconductor", "تي اس ام سي")),
    ("ASML", "ASML Holding", ("asml",)),
    ("SONY", "Sony Group Corporation", ("sony", "سوني")),
    ("NVO", "Novo Nordisk", ("novo nordisk", "novo")),
    ("SAP", "SAP SE", ("sap",)),
    ("MU", "Micron Technology", ("micron", "ميكرون")),
    ("SPY", "SPDR S&P 500 ETF Trust", ("s&p 500", "s&p500", "sp500", "spy", "اس اند بي", "إس آند بي")),
    ("VOO", "Vanguard S&P 500 ETF", ("vanguard s&p", "vanguard sp500")),
    ("VTI", "Vanguard Total Stock Market ETF", ("vanguard total", "total market")),
    ("QQQ", "Invesco QQQ Trust (Nasdaq-100)", ("nasdaq", "nasdaq 100", "nasdaq-100", "qqq", "ناسداك")),
    ("DIA", "SPDR Dow Jones Industrial Average ETF", ("dow", "dow jones", "داو جونز")),
    ("IWM", "iShares Russell 2000 ETF", ("russell 2000", "russell")),
    ("GLD", "SPDR Gold Shares", ("gold", "ذهب", "الذهب")),
    ("SLV", "iShares Silver Trust", ("silver", "فضة", "الفضة")),
    ("USO", "United States Oil Fund", ("oil", "نفط", "البترول", "بترول")),
    ("ARKK", "ARK Innovation ETF", ("ark", "ark innovation", "cathie wood")),
    ("VGT", "Vanguard Information Technology ETF", ("vanguard tech",)),
    ("XLK", "Technology Select Sector SPDR Fund", ("tech etf", "technology etf")),
    ("EEM", "iShares MSCI Emerging Markets ETF", ("emerging markets",)),
    # --- Saudi Exchange (Tadawul): stored as "<code>.SR", data from Sahmk ---
    ("2222.SR", "Saudi Aramco", ("aramco", "saudi aramco", "ارامكو", "أرامكو", "ارامكو السعوديه")),
    ("1120.SR", "Al Rajhi Bank", ("al rajhi", "alrajhi", "rajhi", "الراجحي", "مصرف الراجحي")),
    ("2010.SR", "SABIC", ("sabic", "سابك", "الشركه السعوديه للصناعات الاساسيه")),
    ("7010.SR", "stc (Saudi Telecom Company)", ("stc", "saudi telecom", "اس تي سي", "الاتصالات السعوديه")),
    ("1180.SR", "Saudi National Bank (SNB)", ("snb", "alahli", "ncb", "البنك الاهلي", "البنك الاهلي السعودي")),
    ("1150.SR", "Alinma Bank", ("alinma", "الانماء", "مصرف الانماء")),
    ("1010.SR", "Riyad Bank", ("riyad bank", "بنك الرياض")),
    ("1060.SR", "Saudi Awwal Bank (SAB)", ("sab", "sabb", "alawwal", "البنك السعودي الاول", "ساب")),
    ("1050.SR", "Banque Saudi Fransi", ("fransi", "saudi fransi", "البنك السعودي الفرنسي", "السعودي الفرنسي")),
    ("1140.SR", "Bank Albilad", ("albilad", "al bilad", "بنك البلاد", "البلاد")),
    ("1020.SR", "Bank AlJazira", ("aljazira", "al jazira", "بنك الجزيره", "الجزيره")),
    ("1030.SR", "Saudi Investment Bank (SAIB)", ("saib", "saudi investment bank", "البنك السعودي للاستثمار")),
    ("2280.SR", "Almarai", ("almarai", "المراعي")),
    ("4002.SR", "Mouwasat Medical Services", ("mouwasat", "المواساه")),
    ("4004.SR", "Dallah Healthcare", ("dallah", "دله الصحيه", "دله")),
    ("4013.SR", "Dr. Sulaiman Al Habib Medical", ("al habib", "habib", "سليمان الحبيب", "الحبيب")),
    ("2082.SR", "ACWA Power", ("acwa", "acwa power", "اكوا", "اكوا باور")),
    ("1211.SR", "Ma'aden (Saudi Arabian Mining)", ("maaden", "ma'aden", "معادن")),
    ("2020.SR", "SABIC Agri-Nutrients", ("sabic agri", "agri nutrients", "سابك للمغذيات الزراعيه", "المغذيات")),
    ("2350.SR", "Saudi Kayan Petrochemical", ("kayan", "saudi kayan", "كيان")),
    ("2310.SR", "Sipchem", ("sipchem", "سبكيم")),
    ("2060.SR", "Tasnee", ("tasnee", "التصنيع")),
    ("2290.SR", "Yanbu National Petrochemical (Yansab)", ("yansab", "ينساب")),
    ("4030.SR", "Bahri (National Shipping Co)", ("bahri", "البحري")),
    ("4190.SR", "Jarir Marketing", ("jarir", "جرير", "مكتبه جرير")),
    ("4001.SR", "Abdullah Al Othaim Markets", ("othaim", "al othaim", "العثيم", "اسواق العثيم")),
    ("4161.SR", "BinDawood Holding", ("bindawood", "بن داود")),
    ("1810.SR", "Seera Group", ("seera", "سيرا")),
    ("4003.SR", "United Electronics (eXtra)", ("extra", "اكسترا", "الكترونيات المتحده")),
    ("7020.SR", "Etihad Etisalat (Mobily)", ("mobily", "etihad etisalat", "موبايلي", "اتحاد اتصالات")),
    ("7030.SR", "Zain KSA", ("zain ksa", "zain saudi", "زين السعوديه", "زين")),
    ("5110.SR", "Saudi Electricity Company", ("saudi electricity", "sec", "الكهرباء", "السعوديه للكهرباء")),
    ("1111.SR", "Saudi Tadawul Group", ("tadawul group", "tadawul", "مجموعه تداول", "تداول القابضه")),
    ("4300.SR", "Dar Al Arkan Real Estate", ("dar al arkan", "دار الاركان")),
    ("KSA", "iShares MSCI Saudi Arabia ETF", ("saudi", "saudi arabia", "السعودية", "سعودي", "تداول")),
]

def aliases_for(ticker: str) -> tuple[str, ...]:
    """The display name and known spellings of a curated company ('' if unknown)."""
    for code, name, aliases in _COMPANIES:
        if code == (ticker or "").upper():
            return (name, *aliases)
    return ()


_ARABIC_DIACRITICS = re.compile(r"[ً-ٰٟـ]")


def _norm(text: str) -> str:
    text = _ARABIC_DIACRITICS.sub("", text.strip().lower())
    for src, dst in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ـ", "")):
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text)


def _score(query: str, ticker: str, name: str, aliases: tuple[str, ...]) -> int:
    """Higher is a better match; 0 means no match."""
    q = _norm(query)
    if not q:
        return 0
    if q == ticker.lower() or q == ticker.lower().split(".")[0]:
        return 100
    names = [_norm(name)] + [_norm(a) for a in aliases]
    if q in names:
        return 90
    best = 0
    for n in names:
        if n.startswith(q):
            best = max(best, 70)
        elif any(word.startswith(q) for word in n.split()):
            best = max(best, 60)
        elif len(q) >= 3 and q in n:
            best = max(best, 40)
    if ticker.lower().startswith(q):
        best = max(best, 50)
    return best


def lookup(query: str, limit: int = 8) -> list[dict]:
    scored = []
    for ticker, name, aliases in _COMPANIES:
        s = _score(query, ticker, name, aliases)
        if s:
            scored.append((s, ticker, name))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{"ticker": t, "name": n} for _, t, n in scored[:limit]]
