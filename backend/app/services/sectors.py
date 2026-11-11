"""One small sector taxonomy shared by news and stocks.

World headlines are tagged with these keys (by Claude when a key is set,
otherwise by the keyword rules below), and every stock is mapped onto the
same keys from its provider sector, so "news for my watchlist's industries"
is a simple match on the key.
"""

from __future__ import annotations

import re

# key -> (Arabic label, English label)
SECTORS: dict[str, tuple[str, str]] = {
    "energy": ("الطاقة والنفط", "Energy & oil"),
    "technology": ("التقنية", "Technology"),
    "financials": ("البنوك والتمويل", "Banks & finance"),
    "healthcare": ("الصحة والأدوية", "Healthcare"),
    "consumer": ("الاستهلاك والتجزئة", "Consumer & retail"),
    "industrials": ("الصناعة والنقل", "Industrials & transport"),
    "materials": ("المواد والتعدين", "Materials & mining"),
    "real_estate": ("العقار", "Real estate"),
    "telecom": ("الاتصالات والإعلام", "Telecom & media"),
    "utilities": ("المرافق", "Utilities"),
    "macro": ("الاقتصاد والفائدة", "Economy & rates"),
}

SECTOR_KEYS = list(SECTORS)

# Words that point a headline at a sector (English + Arabic, lower-case).
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "energy": ("oil", "crude", "opec", "gas", "lng", "diesel", "refiner", "energy", "brent", "aramco", "petrol",
               "نفط", "النفط", "خام", "أوبك", "اوبك", "غاز", "ديزل", "مصفا", "مصاف", "الطاقة", "أرامكو", "ارامكو", "برنت"),
    "technology": ("tech", " ai ", "artificial intelligence", "chipmaker", " chip ", " chips ", "semiconductor", "nvidia", "apple", "microsoft",
                   "google", "alphabet", "software", "cloud", "data center", "openai", " meta ",
                   "تقني", "التقنية", "الذكاء الاصطناعي", "رقائق", "أشباه الموصلات", "برمج", "سحاب", "مراكز البيانات"),
    "financials": (" bank ", " banks ", "banking", "lender", "credit", "loan", "insur", "fintech", "brokerage", "jpmorgan", "goldman",
                   "بنك ", "بنوك", "البنوك", "مصرف", "مصارف", "تمويل", "قروض", "ائتمان", "تأمين", "الراجحي"),
    "healthcare": ("drug", "pharma", "health", "fda", "vaccine", "biotech", "hospital", "obesity", "medic",
                   "دواء", "أدوية", "ادوية", "صحية", "الصحي ", "الصحة", "مستشفى", "لقاح", "طبي"),
    "consumer": ("retail", "consumer", "spending", "shoppers", "sales", "walmart", "amazon", "restaurant", "luxury",
                 "تجزئة", "التجزئة", "المستهلك", "استهلاك", "إنفاق", "مبيعات", "مطاعم"),
    "industrials": ("shipping", "freight", "airline", "aviation", "boeing", "airbus", "manufactur", "factory", "defense",
                    "logistics", " port ", " ports ", "شحن", "طيران", "الطيران", "صناع", "مصانع", "نقل", "موانئ", "دفاع", "لوجست"),
    "materials": (" gold ", "copper", "steel", "aluminum", "aluminium", "mining", "metal", "lithium", "chemical", "fertil",
                  "ذهب", "الذهب", "نحاس", "حديد", "صلب", "ألمنيوم", "تعدين", "معادن", "معدن", "بتروكيماو", "سابك", "أسمدة"),
    "real_estate": ("housing", "home sales", "mortgage", "real estate", "property", "reit", "construction",
                    "عقار", "العقار", "إسكان", "اسكان", "رهن", "بناء", "مقاولات"),
    "telecom": ("telecom", "5g", "broadband", "streaming", "media", "netflix", "satellite", "starlink",
                "اتصالات", "الاتصالات", "إعلام", "اعلام", "أقمار", "بث"),
    "utilities": ("utility", "utilities", "power grid", "electricity", "water", "renewable", "solar", "wind farm",
                  "كهرباء", "الكهرباء", "مياه", "المياه", "طاقة متجددة", "شمسي"),
    "macro": (" fed ", "federal reserve", "interest rate", "rates", "inflation", "cpi", "gdp", "jobs", "unemployment",
              "tariff", "trade war", "recession", "dollar", "treasury", "yield", "central bank", "economy", "stocks",
              "s&p", "nasdaq", " dow ", "tasi", "تاسي", "الفيدرالي", "الفائدة", "التضخم", "الناتج المحلي", "البطالة",
              "رسوم جمركية", "الدولار", "السندات", "البنك المركزي", "الاقتصاد", "الأسهم", "السوق", "مؤشر"),
}


# Tag for a headline that is not market news at all (sport, entertainment,
# lifestyle, personal-finance advice, shopping deals). The general feeds carry
# many of these; they are hidden from every news list.
OFF_TOPIC = "none"

_OFF_TOPIC_EN = re.compile(
    r"(^(i'm|i am|i have|i want|my |we're|we are|we have|should i|can i|how (do|can|should) i|is it (ok|too late)|dear )"
    r"|\b(horoscope|recipe|celebrity|celebrities|movie review|film review|box office|tv show|tv series|reality show|"
    r"nfl|nba|mlb|nhl|premier league|champions league|world cup|olympics?|super bowl|grand prix|grammys?|oscars?|emmys?|"
    r"fashion week|red carpet|wedding|divorce|dating|royal family|weather forecast|lottery|powerball|mega millions|"
    r"crossword|wordle|quiz|best credit cards?|credit card (deals|rewards|perks)|mortgage rates today|"
    r"(savings|cd|heloc|refinance) rates today|black friday deals?|cyber monday deals?|prime day deals?|"
    r"deals? of the day|gift guide|gift ideas|coupons?|how to (save|budget|retire)|retire(ment)? (at|with) \$?\d|"
    r"social security (check|checks|payment|cola)|if you('d| had) invested|net worth of)\b)", re.IGNORECASE)
_OFF_TOPIC_AR = re.compile(
    r"(مباراة|مباريات|الدوري|دوري أبطال|كأس العالم|المنتخب|منتخب|لاعب|مدرب|هدف قاتل|ريال مدريد|برشلونة|أولمبياد|"
    r"فيلم|مسلسل|الفنان|الفنانة|الممثل|الممثلة|مهرجان|أغنية|ألبوم|حفل زفاف|طلاق|الأبراج|برجك|حالة الطقس|"
    r"وصفة|طبق اليوم|مشاهير|نجم الكرة|نجمة)")


def off_topic(headline: str) -> bool:
    """True when a headline is clearly not business, economy or market news."""
    text = (headline or "").strip()
    return bool(_OFF_TOPIC_EN.search(text) or _OFF_TOPIC_AR.search(text))


def on_topic(tags: list[str] | None) -> bool:
    return OFF_TOPIC not in (tags or [])


def keyword_sectors(headline: str) -> list[str]:
    """Best-effort tags from keywords: OFF_TOPIC for a headline that is not
    market news, otherwise the matching sectors, or 'macro' when nothing more
    specific matches."""
    if off_topic(headline):
        return [OFF_TOPIC]
    text = " " + re.sub(r"[^\w&]+", " ", (headline or "").lower()) + " "
    found = [key for key, words in _KEYWORDS.items() if any(w in text for w in words)]
    specific = [k for k in found if k != "macro"]
    if specific:
        return specific[:3] + (["macro"] if "macro" in found and len(specific) < 3 else [])
    return ["macro"]


# Provider sector names -> our keys. Alpha Vantage uses SEC-style groups
# ("ENERGY & TRANSPORTATION"); Sahmk uses Tadawul sector names in Arabic.
_ASSET_RULES: list[tuple[tuple[str, ...], str]] = [
    (("energy", "oil", "gas", "الطاقة", "نفط"), "energy"),
    (("technology", "software", "semiconductor", "تقنية", "التطبيقات", "البرمجيات"), "technology"),
    (("financ", "bank", "insur", "capital market", "البنوك", "بنوك", "التأمين", "تأمين", "الاستثمار والتمويل", "الخدمات المالية"), "financials"),
    (("life sciences", "health", "pharma", "biotech", "الرعاية الصحية", "الأدوية"), "healthcare"),
    (("trade & services", "retail", "consumer", "food", "beverage", "تجزئة", "الأغذية", "السلع", "الاستهلاك", "المطاعم", "الإعلام والترفيه"), "consumer"),
    (("manufacturing", "industrial", "transport", "aerospace", "النقل", "السلع الرأسمالية", "الخدمات التجارية والمهنية"), "industrials"),
    (("material", "chemical", "mining", "metal", "المواد الأساسية", "بتروكيماو"), "materials"),
    (("real estate", "construction", "reit", "العقار", "الصناديق العقارية"), "real_estate"),
    (("telecom", "communication", "media", "الاتصالات"), "telecom"),
    (("utilit", "المرافق"), "utilities"),
]


def sector_for_asset(sector: str | None, industry: str | None = None) -> str:
    """Our sector key for a stock; 'macro' when we can't tell. The provider's
    sector decides; the industry only splits Alpha Vantage's combined
    "ENERGY & TRANSPORTATION" group and fills in when the sector is missing."""
    sec = (sector or "").lower()
    ind = (industry or "").lower()
    if "transportation" in sec and any(w in ind for w in ("transport", "air", "rail", "truck", "ship", "courier")):
        return "industrials"
    for text in (sec, ind):
        if not text:
            continue
        for words, key in _ASSET_RULES:
            if any(w in text for w in words):
                return key
    return "macro"


def label(key: str, lang: str) -> str:
    ar, en = SECTORS.get(key, (key, key))
    return en if lang == "en" else ar

