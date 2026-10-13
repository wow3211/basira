import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import PriceChart from "../components/PriceChart";
import { getOrFetchAsset, refreshAsset } from "../api/assets";
import { addToWatchlist, getWatchlist, removeFromWatchlist } from "../api/watchlist";

function formatNumber(value) {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(value);
}

// UC03 - Arabic labels/formatting for the three ratios ratio_engine.py
// currently computes. Kept as a lookup table (rather than branching in the
// render) so adding a fourth ratio later is a one-line addition here.
const RATIO_DISPLAY = {
  "Current Ratio": {
    label: "نسبة التداول",
    format: (v) => `${formatNumber(v)}x`,
  },
  "Debt-to-Equity": {
    label: "الدين إلى حقوق الملكية",
    format: (v) => `${formatNumber(v)}x`,
  },
  "Net Profit Margin": {
    label: "هامش الربح الصافي",
    format: (v) => `${formatNumber(v * 100)}%`,
  },
};

const RISK_DISPLAY = {
  Low: { label: "منخفض", className: "bg-green-500/15 text-green-300 border-green-400/30" },
  Medium: { label: "متوسط", className: "bg-yellow-500/15 text-yellow-300 border-yellow-400/30" },
  High: { label: "عالي", className: "bg-red-500/15 text-red-300 border-red-400/30" },
};

function RiskBadge({ risk }) {
  const display = RISK_DISPLAY[risk] || { label: risk, className: "bg-basira-cream/10 text-basira-cream-dim" };
  return (
    <span className={`text-xs px-2.5 py-1 rounded-full border font-semibold ${display.className}`}>
      {display.label}
    </span>
  );
}

// UC03 (news-sentiment half) - thresholds mirror news_engine.py's own
// BULLISH_THRESHOLD/BEARISH_THRESHOLD so the badge always agrees with
// whether that article became a strength/risk bullet on the thesis card.
function sentimentBadge(score) {
  if (score === null || score === undefined) {
    return { label: "غير مصنف", className: "bg-basira-cream/10 text-basira-cream-dim border-basira-cream/20" };
  }
  if (score >= 0.15) {
    return { label: "إيجابي", className: "bg-green-500/15 text-green-300 border-green-400/30" };
  }
  if (score <= -0.15) {
    return { label: "سلبي", className: "bg-red-500/15 text-red-300 border-red-400/30" };
  }
  return { label: "محايد", className: "bg-basira-cream/10 text-basira-cream-dim border-basira-cream/20" };
}

function formatNewsDate(value) {
  if (!value) return "—";
  try {
    return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" }).format(
      new Date(value)
    );
  } catch {
    return "—";
  }
}

export default function Dashboard() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [asset, setAsset] = useState(null);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [watched, setWatched] = useState(new Set());
  const [watchBusy, setWatchBusy] = useState(false);
  const [searchParams] = useSearchParams();

  // UC06 - know which tickers are already on the user's watchlist so the
  // button can say "add" or "remove" correctly.
  useEffect(() => {
    getWatchlist()
      .then((items) => setWatched(new Set(items.map((i) => i.ticker))))
      .catch(() => {});
  }, []);

  // Arriving from the watchlist page (/dashboard?ticker=AAPL) opens that stock directly.
  useEffect(() => {
    const t = searchParams.get("ticker");
    if (t) {
      setQuery(t.toUpperCase());
      runSearch(t.toUpperCase());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function _describeError(err) {
    // 502 from our backend means Alpha Vantage itself rejected the ticker
    // or no API key is configured yet - surface that message directly
    // rather than a generic "something went wrong".
    const detail = err.response?.data?.detail || "";
    if (detail.includes("No Alpha Vantage API key configured")) {
      return "ما فيه مفتاح API لـ Alpha Vantage معطى بعد — أضِفه من لوحة الإدارة (تبويب مفاتيح الـ API).";
    }
    if (detail.toLowerCase().includes("rate limit") || detail.toLowerCase().includes("spreading out")) {
      return "وصلت الحد الأقصى للطلبات المجانية من Alpha Vantage مؤقتاً — انتظر دقيقة وجرب مرة ثانية.";
    }
    return detail || "صار خطأ غير متوقع، جرب مرة ثانية.";
  }

  function handleSearch(e) {
    e.preventDefault();
    runSearch(query.trim().toUpperCase());
  }

  async function runSearch(ticker) {
    if (!ticker) return;

    setLoading(true);
    setError("");
    setAsset(null);
    try {
      const data = await getOrFetchAsset(ticker);
      setAsset(data);
    } catch (err) {
      setError(_describeError(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleWatch() {
    if (!asset) return;
    setWatchBusy(true);
    setError("");
    try {
      const next = new Set(watched);
      if (watched.has(asset.ticker)) {
        await removeFromWatchlist(asset.ticker);
        next.delete(asset.ticker);
      } else {
        await addToWatchlist(asset.ticker);
        next.add(asset.ticker);
      }
      setWatched(next);
    } catch (err) {
      // 409 = already in the watchlist (the report's alternative flow).
      if (err.response?.status === 409) {
        setWatched(new Set(watched).add(asset.ticker));
      } else {
        setError("ما قدرنا نحدّث قائمة المتابعة، جرب مرة ثانية.");
      }
    } finally {
      setWatchBusy(false);
    }
  }

  // Lets the user force a re-fetch for a ticker we already have cached -
  // needed e.g. right after a new feature (like news sentiment) ships, since
  // an asset searched before that point has no data for it yet and a plain
  // search just re-reads the old cached row instead of hitting Alpha Vantage
  // again. Always calls POST /refresh directly (never the GET-first path).
  async function handleForceRefresh() {
    if (!asset) return;
    setRefreshing(true);
    setError("");
    try {
      const data = await refreshAsset(asset.ticker);
      setAsset(data);
    } catch (err) {
      setError(_describeError(err));
    } finally {
      setRefreshing(false);
    }
  }

  const latestPrice = asset?.prices?.[0];
  const latestStatement = asset?.financial_statements?.[0];
  const thesis = asset?.investment_thesis;
  const ratios = asset?.financial_ratios || [];
  const newsArticles = asset?.news_articles || [];

  return (
    <div className="max-w-4xl mx-auto px-6 py-16">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <h1 className="text-3xl font-bold mb-2">أهلاً، {user?.full_name} 👋</h1>
        <p className="text-basira-cream-dim mb-8">دوّر على أي سهم برمزه (Ticker)، مثل AAPL أو TSLA.</p>

        <form onSubmit={handleSearch} className="flex flex-wrap gap-3 mb-8">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="اكتب رمز السهم... مثلاً AAPL"
            className="flex-1 min-w-[220px] rounded-xl bg-basira-navy-light border border-basira-cream/20 px-4 py-3 text-basira-cream placeholder:text-basira-cream-dim/60 focus:outline-none focus:border-basira-cream/50"
            dir="ltr"
          />
          <button
            type="submit"
            disabled={loading}
            className="px-8 py-3 rounded-xl bg-basira-cream text-basira-navy font-bold hover:opacity-90 transition-opacity disabled:opacity-50"
          >
            {loading ? "يجيب البيانات..." : "بحث"}
          </button>
        </form>

        <AnimatePresence mode="wait">
          {error && (
            <motion.div
              key="error"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="rounded-xl border border-red-400/30 bg-red-500/10 text-red-200 p-4 mb-6"
            >
              {error}
            </motion.div>
          )}

          {asset && (
            <motion.div
              key={asset.ticker}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.4 }}
              className="space-y-6"
            >
              {/* UC03 - XAI Investment Thesis card, shown at the top of the
                  dashboard per the report's spec (Requirement: "Beginner
                  Investors 01"). */}
              {thesis ? (
                <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8 space-y-5">
                  <div className="flex items-center justify-between flex-wrap gap-3">
                    <h2 className="text-lg font-bold">بطاقة الأطروحة الاستثمارية (XAI)</h2>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-basira-cream-dim">التقييم العام:</span>
                      <RiskBadge risk={thesis.overall_assessment} />
                    </div>
                  </div>

                  {thesis.strengths.length > 0 && (
                    <div>
                      <p className="text-sm font-semibold text-green-300 mb-2">✓ نقاط القوة</p>
                      <ul className="space-y-1.5">
                        {thesis.strengths.map((s, i) => (
                          <li key={i} className="text-sm text-basira-cream-dim leading-relaxed" dir={s.startsWith('"') ? "ltr" : undefined}>
                            {s}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {thesis.risks.length > 0 && (
                    <div>
                      <p className="text-sm font-semibold text-red-300 mb-2">⚠ نقاط الخطر</p>
                      <ul className="space-y-1.5">
                        {thesis.risks.map((r, i) => (
                          <li key={i} className="text-sm text-basira-cream-dim leading-relaxed" dir={r.startsWith('"') ? "ltr" : undefined}>
                            {r}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {thesis.strengths.length === 0 && thesis.risks.length === 0 && (
                    <p className="text-sm text-basira-cream-dim">
                      كل النسب متوسطة الخطورة حالياً — ما فيه نقاط قوة أو خطر بارزة نبرزها.
                    </p>
                  )}
                </div>
              ) : (
                asset && (
                  <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-6">
                    <p className="text-sm text-basira-cream-dim">
                      ما فيه بيانات مالية كافية لهذا السهم لتوليد بطاقة الأطروحة الاستثمارية بعد.
                    </p>
                  </div>
                )
              )}

              <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8 space-y-6">
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div>
                    <div className="flex items-baseline gap-3 flex-wrap">
                      <h2 className="text-2xl font-bold" dir="ltr">
                        {asset.ticker}
                      </h2>
                      <span className="text-basira-cream-dim">{asset.asset_name}</span>
                    </div>
                    <p className="text-sm text-basira-cream-dim/70 mt-1">
                      {[asset.sector, asset.exchange].filter(Boolean).join(" · ") || "—"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={handleToggleWatch}
                      disabled={watchBusy}
                      className={`text-xs px-3 py-2 rounded-lg border transition-colors disabled:opacity-50 ${
                        watched.has(asset.ticker)
                          ? "border-yellow-400/40 text-yellow-300 bg-yellow-500/10 hover:bg-yellow-500/20"
                          : "border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10"
                      }`}
                    >
                      {watched.has(asset.ticker) ? "★ في قائمة المتابعة" : "☆ إضافة لقائمة المتابعة"}
                    </button>
                  <button
                    type="button"
                    onClick={handleForceRefresh}
                    disabled={refreshing}
                    className="text-xs px-3 py-2 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 transition-colors disabled:opacity-50"
                    title="يسحب أحدث سعر وقوائم مالية وأخبار لهذا السهم من المصدر الخارجي الآن"
                  >
                    {refreshing ? "يحدّث..." : "⟳ تحديث البيانات"}
                  </button>
                  </div>
                </div>

                {latestPrice ? (
                  <>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    <Stat label="آخر إغلاق" value={`$${formatNumber(latestPrice.close_price)}`} />
                    <Stat label="أعلى سعر" value={`$${formatNumber(latestPrice.high_price)}`} />
                    <Stat label="أقل سعر" value={`$${formatNumber(latestPrice.low_price)}`} />
                    <Stat label="الكمية المتداولة" value={formatNumber(latestPrice.volume)} />
                  </div>
                  <PriceChart prices={asset.prices} />
                  </>
                ) : (
                  <p className="text-basira-cream-dim">ما فيه بيانات أسعار لهذا السهم بعد.</p>
                )}

                {latestStatement && (
                  <div className="border-t border-basira-cream/10 pt-6">
                    <h3 className="font-bold mb-3">آخر قوائم مالية ({latestStatement.year} - ربع {latestStatement.quarter})</h3>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                      <Stat label="الإيرادات" value={`$${formatNumber(latestStatement.revenue)}`} />
                      <Stat label="صافي الدخل" value={`$${formatNumber(latestStatement.net_income)}`} />
                      <Stat label="إجمالي الدين" value={`$${formatNumber(latestStatement.total_debt)}`} />
                      <Stat label="حقوق الملكية" value={`$${formatNumber(latestStatement.total_equity)}`} />
                    </div>
                  </div>
                )}

                {ratios.length > 0 && (
                  <div className="border-t border-basira-cream/10 pt-6">
                    <h3 className="font-bold mb-3">تفصيل النسب المالية</h3>
                    <div className="space-y-3">
                      {ratios.map((ratio) => {
                        const display = RATIO_DISPLAY[ratio.ratio_name] || {
                          label: ratio.ratio_name,
                          format: formatNumber,
                        };
                        return (
                          <div key={ratio.ratio_name} className="rounded-xl bg-basira-navy px-4 py-3">
                            <div className="flex items-center justify-between gap-3 mb-1.5">
                              <div className="flex items-center gap-2">
                                <span className="font-semibold text-sm">{display.label}</span>
                                <span className="text-sm text-basira-cream-dim" dir="ltr">
                                  {display.format(ratio.value)}
                                </span>
                              </div>
                              <RiskBadge risk={ratio.risk_label} />
                            </div>
                            <p className="text-xs text-basira-cream-dim/80 leading-relaxed">{ratio.explanation}</p>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {newsArticles.length > 0 ? (
                  <div className="border-t border-basira-cream/10 pt-6">
                    <h3 className="font-bold mb-3">آخر الأخبار وتحليل المشاعر</h3>
                    <div className="space-y-3">
                      {newsArticles.map((article) => {
                        const display = sentimentBadge(article.sentiment_score);
                        return (
                          <a
                            key={article.url}
                            href={article.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="block rounded-xl bg-basira-navy px-4 py-3 hover:bg-basira-navy/70 transition-colors"
                          >
                            <div className="flex items-start justify-between gap-3 mb-1.5">
                              <span dir="ltr" className="block text-right font-semibold text-sm leading-relaxed">{article.headline}</span>
                              <span
                                className={`shrink-0 text-xs px-2.5 py-1 rounded-full border font-semibold ${display.className}`}
                              >
                                {display.label}
                              </span>
                            </div>
                            <p className="text-xs text-basira-cream-dim/70" dir="ltr">
                              {article.source} · {formatNewsDate(article.publish_date)}
                            </p>
                          </a>
                        );
                      })}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-basira-cream-dim/50">ما فيه أخبار حديثة لهذا السهم بعد.</p>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {!asset && !error && !loading && (
          <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8">
            <p className="text-basira-cream-dim leading-relaxed">
              دوّر على رمز أي سهم فوق عشان تشوف بطاقة التحليل الاستثماري (XAI) وآخر سعر وبيانات القوائم المالية. لو
              أول مرة يندوّر على هذا السهم، بنجيب بياناته الحين من مصدر خارجي (Alpha Vantage) — قد ياخذ كم ثانية.
            </p>
          </div>
        )}
      </motion.div>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div>
      <p className="text-xs text-basira-cream-dim/70 mb-1">{label}</p>
      <p className="font-bold" dir="ltr">
        {value}
      </p>
    </div>
  );
}
