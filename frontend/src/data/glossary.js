// Plain-language explanations of the financial terms shown on the screens.
// Each entry: a short definition and how to read the number. Educational
// wording only - it explains what a figure means, never what to do with it.
export const GLOSSARY = {
  price: {
    ar: { term: "سعر الإغلاق", text: "آخر سعر انتهى عليه السهم في يوم التداول المكتوب تحته. مو سعر لحظي، فممكن يختلف عن السعر اللي تشوفه الحين في السوق." },
    en: { term: "Closing price", text: "The last price of the trading day shown below it. It is not a live price, so it can differ from what the market shows right now." },
  },
  pe: {
    ar: { term: "مكرر الربحية (P/E)", text: "سعر السهم مقسوم على ربح السهم في سنة. يعني كم ريال تدفع مقابل كل ريال ربح. المكرر العالي معناه إن السوق متوقع نمو، أو إن السعر مرتفع مقارنة بالأرباح. ما ينحسب للشركة الخسرانة." },
    en: { term: "Price-to-earnings (P/E)", text: "The share price divided by one year of earnings per share: how much you pay for each unit of profit. A high P/E means the market expects growth, or that the price is high compared with profits. It is not calculated for a loss-making company." },
  },
  eps: {
    ar: { term: "ربحية السهم (EPS)", text: "صافي ربح الشركة مقسوم على عدد أسهمها. يعني نصيب السهم الواحد من الربح. لو الرقم بالسالب فالشركة خسرانة." },
    en: { term: "Earnings per share (EPS)", text: "The company's net profit divided by its number of shares: the profit that belongs to one share. A negative number means the company made a loss." },
  },
  dividend: {
    ar: { term: "التوزيعات للسهم", text: "المبلغ النقدي اللي توزعه الشركة على كل سهم في السنة. صفر معناه إن الشركة ما توزع، وكثير من شركات النمو تحتفظ بأرباحها عشان تتوسع." },
    en: { term: "Dividend per share", text: "The cash a company pays out for each share in a year. Zero means it pays no dividend; many growing companies keep their profits to expand." },
  },
  dividendYield: {
    ar: { term: "عائد التوزيعات", text: "التوزيعات السنوية للسهم مقسومة على سعره. مثلاً 3% يعني كل 100 ريال في السهم توزع 3 ريال في السنة لو استمرت التوزيعات نفسها. العائد يتغير مع تغير السعر." },
    en: { term: "Dividend yield", text: "The yearly dividend per share divided by the share price. For example, 3% means each 100 invested pays 3 a year if the dividend stays the same. The yield changes when the price changes." },
  },
  high: {
    ar: { term: "أعلى سعر", text: "أعلى سعر وصله السهم خلال يوم التداول." },
    en: { term: "High", text: "The highest price the share reached during the trading day." },
  },
  low: {
    ar: { term: "أدنى سعر", text: "أدنى سعر نزل له السهم خلال يوم التداول." },
    en: { term: "Low", text: "The lowest price the share fell to during the trading day." },
  },
  volume: {
    ar: { term: "الكمية المتداولة", text: "عدد الأسهم اللي انباعت وانشرت في اليوم. الكمية العالية معناها اهتمام كبير بالسهم ذاك اليوم." },
    en: { term: "Volume", text: "The number of shares that changed hands during the day. A high volume means strong interest in the share that day." },
  },
  revenue: {
    ar: { term: "الإيرادات", text: "كل المبالغ اللي دخلت للشركة من بيع منتجاتها وخدماتها في الفترة، قبل خصم أي مصاريف." },
    en: { term: "Revenue", text: "All the money the company earned from selling its products and services in the period, before any costs are taken off." },
  },
  netIncome: {
    ar: { term: "صافي الدخل", text: "اللي يبقى من الإيرادات بعد خصم كل المصاريف والضرائب. لو بالسالب فالشركة خسرت في هالفترة." },
    en: { term: "Net income", text: "What is left of the revenue after all costs and taxes. A negative number means the company lost money in the period." },
  },
  totalDebt: {
    ar: { term: "إجمالي الدين", text: "المبالغ اللي على الشركة لازم تسددها، مثل القروض والسندات." },
    en: { term: "Total debt", text: "The money the company owes and must pay back, such as loans and bonds." },
  },
  totalEquity: {
    ar: { term: "حقوق الملكية", text: "اللي يبقى للمساهمين لو باعت الشركة كل أصولها وسددت كل ديونها." },
    en: { term: "Shareholders' equity", text: "What would be left for the shareholders if the company sold all its assets and paid all its debts." },
  },
  "Current Ratio": {
    ar: { term: "نسبة التداول", text: "الأصول اللي تتحول لنقد خلال سنة مقسومة على الالتزامات المستحقة خلال سنة. أكثر من 1 معناه إن الشركة تقدر تغطي التزاماتها القريبة." },
    en: { term: "Current ratio", text: "Assets that turn into cash within a year divided by the bills due within a year. Above 1 means the company can cover its short-term obligations." },
  },
  "Debt-to-Equity": {
    ar: { term: "الدين إلى حقوق الملكية", text: "ديون الشركة مقسومة على حقوق المساهمين. كل ما زادت النسبة زاد اعتماد الشركة على الاقتراض. البنوك طبيعي تكون نسبتها أعلى من غيرها." },
    en: { term: "Debt-to-equity", text: "The company's debt divided by its shareholders' equity. The higher it is, the more the company relies on borrowing. Banks normally have a higher ratio than other companies." },
  },
  "Net Profit Margin": {
    ar: { term: "هامش الربح الصافي", text: "صافي الدخل مقسوم على الإيرادات. مثلاً 20% يعني إن الشركة تحتفظ بـ 20 ريال ربح من كل 100 ريال مبيعات." },
    en: { term: "Net profit margin", text: "Net income divided by revenue. For example, 20% means the company keeps 20 as profit from every 100 of sales." },
  },
  sentiment: {
    ar: { term: "نبرة الخبر", text: "تقدير آلي: هل الخبر إيجابي أو سلبي أو محايد لهالشركة بالذات. هو قراءة للخبر، مو توقع لحركة السعر." },
    en: { term: "News sentiment", text: "An automatic estimate of whether an article is positive, negative or neutral for this company. It reads the news; it does not predict the price." },
  },
};
