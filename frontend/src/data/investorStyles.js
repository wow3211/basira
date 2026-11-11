// The published methods of four great investors: when, how and why they buy.
// The goal is to learn the METHOD, not to copy anyone's trades. Every lens on
// a stock is calculated from these rules (backend: services/investor_lenses.py).

export const INVESTORS = [
  {
    key: "buffett",
    sid: "LB",
    name: { ar: "وارن بافت", en: "Warren Buffett" },
    tag: { ar: "شركة رائعة بسعر معقول", en: "A wonderful company at a fair price" },
    when: {
      ar: "لما يلقى شركة ممتازة وفاهمها، وسعرها معقول. ما يهمه يشتري أرخص سهم، يهمه يشتري أفضل شركة بسعر ما يبالغ.",
      en: "When he finds an excellent business he understands, at a sensible price. Not the cheapest stock, the best business without overpaying.",
    },
    how: {
      ar: [
        "أرباح ثابتة ومثبتة، مو توقعات مستقبلية ولا شركات تحاول تتعافى.",
        "عائد جيد على حقوق المساهمين مع دين قليل أو بدون دين.",
        "إدارة موجودة وقوية.",
        "نشاط بسيط يقدر يفهمه.",
        "سعر معروف ومعقول قبل ما يتكلم في الصفقة.",
      ],
      en: [
        "Demonstrated, consistent earning power, not forecasts or turnarounds.",
        "Good returns on equity with little or no debt.",
        "Management already in place.",
        "A simple business he can understand.",
        "A known, sensible price.",
      ],
    },
    why: {
      ar: "لأنه يشتري السهم كأنه يشتري الشركة كاملة ويبقى معها سنين؛ الشركة الممتازة تكبر قيمتها مع الوقت، فالسعر المعقول يكفي.",
      en: "He buys a share as if buying the whole business for years; a great business grows its value over time, so a fair price is enough.",
    },
    quote: { text: "It's far better to buy a wonderful company at a fair price than a fair company at a wonderful price.", by: "Berkshire Hathaway, 1989 letter" },
    sources: [
      { label: "Berkshire Hathaway – Acquisition criteria", url: "https://www.berkshirehathaway.com/2001ar/acq.html" },
      { label: "Berkshire Hathaway – 1989 Chairman's letter", url: "https://www.berkshirehathaway.com/letters/1989.html" },
    ],
  },
  {
    key: "graham",
    sid: "LG",
    name: { ar: "بنجامين جراهام", en: "Benjamin Graham" },
    tag: { ar: "أبو الاستثمار القيمي وأستاذ بافت", en: "Father of value investing, Buffett's teacher" },
    when: {
      ar: "لما يكون السعر أقل بوضوح من قيمة الشركة المحسوبة بحذر، عشان يكون عنده هامش أمان لو أخطأ.",
      en: "When the price is clearly below a cautious estimate of value, leaving a margin of safety in case he is wrong.",
    },
    how: {
      ar: [
        "مكرر الربحية (السعر ÷ ربح السهم) 15 أو أقل.",
        "السعر ما يزيد عن 1.5 مرة القيمة الدفترية.",
        "أو حاصل ضرب الاثنين 22.5 أو أقل.",
        "مركز مالي قوي: الأصول المتداولة ضعف الخصوم المتداولة على الأقل.",
        "شركة تربح وتوزع أرباح.",
      ],
      en: [
        "P/E (price ÷ earnings per share) of 15 or less.",
        "Price at most 1.5 times book value.",
        "Or the two multiplied at most 22.5.",
        "A strong position: current assets at least twice current liabilities.",
        "A profitable company that pays a dividend.",
      ],
    },
    why: {
      ar: "لأن السوق على المدى القصير يتحرك بالعاطفة، والشراء الرخيص يحميك من أخطاء التقدير ومن مزاج السوق.",
      en: "Because markets move on emotion in the short run, and buying cheaply protects you from your own errors and the market's mood.",
    },
    quote: null,
    sources: [
      { label: "The Intelligent Investor, ch. 14 (via Wikipedia: Graham number)", url: "https://en.wikipedia.org/wiki/Graham_number" },
    ],
  },
  {
    key: "lynch",
    sid: "LL",
    name: { ar: "بيتر لينش", en: "Peter Lynch" },
    tag: { ar: "النمو بسعر معقول", en: "Growth at a reasonable price" },
    when: {
      ar: "لما تكون الشركة تنمو أرباحها والسوق ما سعّر هالنمو للحين: مكرر الربحية قريب من نسبة النمو أو أقل.",
      en: "When earnings are growing and the market has not priced that growth yet: a P/E close to or below the growth rate.",
    },
    how: {
      ar: [
        "PEG = مكرر الربحية ÷ نسبة نمو الأرباح. حوالي 1 يعني سعر عادل، وأقل من 1 أرخص.",
        "يصنّف كل سهم: بطيء النمو، ثابت (Stalwart)، سريع النمو، دوري، متعافي، أو شركة عندها أصول مخفية.",
        "يفهم الشركة ويقدر يشرح ليش اشتراها بجملتين.",
        "يفحص الميزانية ويتجنب الديون الثقيلة.",
      ],
      en: [
        "PEG = P/E ÷ earnings growth. About 1 is fair, below 1 is cheaper.",
        "Classifies every stock: slow grower, stalwart, fast grower, cyclical, turnaround or asset play.",
        "Knows what he owns and can explain why in two sentences.",
        "Checks the balance sheet and avoids heavy debt.",
      ],
    },
    why: {
      ar: "لأن سعر السهم على المدى الطويل يلحق الأرباح؛ فإذا اشتريت النمو بسعر معقول، الأرباح المتزايدة ترفع قيمة السهم.",
      en: "Because over time a share price follows earnings; buying growth at a fair price lets rising earnings lift the value.",
    },
    quote: { text: "The P/E ratio of any company that's fairly priced will equal its growth rate.", by: "One Up on Wall Street, 1989" },
    sources: [{ label: "Wikipedia: PEG ratio", url: "https://en.wikipedia.org/wiki/PEG_ratio" }],
  },
  {
    key: "templeton",
    sid: "LT",
    name: { ar: "جون تمبلتون", en: "John Templeton" },
    tag: { ar: "اشترِ وقت أقصى تشاؤم", en: "Buy at maximum pessimism" },
    when: {
      ar: "لما يكون الكل خايف والسعر نازل بقوة، بشرط إن الشركة نفسها لسا لها قيمة حقيقية.",
      en: "When everyone is afraid and the price has fallen hard, as long as the business itself still has real value.",
    },
    how: {
      ar: [
        "يدور على أسهم نزلت كثير والأخبار عنها سلبية.",
        "يركز على القيمة مو على اتجاه السوق والتوقعات.",
        "ينوّع ويبحث في أسواق كثيرة عن الفرص.",
        "يذاكر ويشتغل كثير قبل ما يقرر.",
      ],
      en: [
        "Looks for stocks that fell a lot with negative news around them.",
        "Focuses on value, not on market trends and outlooks.",
        "Diversifies and searches many markets for bargains.",
        "Does a lot of homework before deciding.",
      ],
    },
    why: {
      ar: "لأن الخوف يخلي الناس يبيعون بأقل من القيمة، ولما يرجع الهدوء يرجع السعر للقيمة.",
      en: "Because fear makes people sell below value, and when calm returns the price tends to move back toward value.",
    },
    quote: { text: "The time of maximum pessimism is the best time to buy, and the time of maximum optimism is the best time to sell.", by: "Templeton's maxims" },
    sources: [{ label: "The 22 maxims of John Templeton", url: "https://novelinvestor.com/maxims-john-templeton/" }],
  },
];

// Labels of the calculated checks (keys from investor_lenses.py).
export const CHECKS = {
  pe_max_15: { ar: "مكرر الربحية 15 أو أقل", en: "P/E 15 or less" },
  pb_max_1_5: { ar: "السعر ≤ 1.5 مرة القيمة الدفترية", en: "Price ≤ 1.5 × book value" },
  pe_x_pb_max_22_5: { ar: "مكرر الربحية × مكرر القيمة الدفترية ≤ 22.5", en: "P/E × P/B ≤ 22.5" },
  current_ratio_min_2: { ar: "الأصول المتداولة ضعف الخصوم المتداولة", en: "Current ratio at least 2" },
  positive_earnings: { ar: "الشركة تربح", en: "Profitable" },
  pays_dividend: { ar: "توزع أرباح", en: "Pays a dividend" },
  consistent_earning_power: { ar: "أرباح ثابتة (ربح الآن وقبل سنة، وتدفق نقدي حر موجب)", en: "Consistent earning power (profit now and a year ago, positive free cash flow)" },
  roe_min_15: { ar: "عائد على حقوق المساهمين 15% أو أكثر", en: "Return on equity 15% or more" },
  little_debt: { ar: "دين قليل (الدين ≤ نصف حقوق المساهمين)", en: "Little debt (debt ≤ half of equity)" },
  fair_price: { ar: "السعر ≤ أعلى القيمة العادلة", en: "Price ≤ top of the fair-value range" },
  peg_max_1: { ar: "PEG واحد أو أقل", en: "PEG of 1 or less" },
  earnings_growing: { ar: "الأرباح تنمو", en: "Earnings are growing" },
  low_debt: { ar: "ميزانية قوية (الدين ≤ حقوق المساهمين)", en: "Strong balance sheet (debt ≤ equity)" },
  fell_30_from_high: { ar: "نزل 30% أو أكثر عن أعلى سعر في سنة", en: "Down 30% or more from its 1-year high" },
  bad_news_mood: { ar: "مزاج الأخبار سلبي", en: "News mood is negative" },
  still_has_value: { ar: "السعر تحت منتصف القيمة العادلة", en: "Price below the middle of fair value" },
};

export const FIT = {
  fits: { ar: "يحقق كل الشروط", en: "Meets all criteria", cls: "bg-emerald-400/15 text-emerald-300" },
  partly: { ar: "يحقق نصف الشروط أو أكثر", en: "Meets half or more", cls: "bg-amber-400/15 text-amber-300" },
  no: { ar: "يحقق أقل من نصف الشروط", en: "Meets fewer than half", cls: "bg-red-400/15 text-red-300" },
  insufficient: { ar: "بيانات ناقصة", en: "Not enough data", cls: "bg-basira-cream/10 text-basira-cream-dim" },
};

export const LYNCH_CATEGORY = {
  slow_grower: { ar: "بطيء النمو", en: "Slow grower" },
  stalwart: { ar: "ثابت (Stalwart)", en: "Stalwart" },
  fast_grower: { ar: "سريع النمو", en: "Fast grower" },
  turnaround: { ar: "شركة تحاول تتعافى", en: "Turnaround" },
  declining: { ar: "أرباحه تتراجع", en: "Shrinking earnings" },
};
