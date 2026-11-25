import Term from "../components/Term";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import PriceHistoryChart from "../components/PriceHistoryChart";
import FairValueCard from "../components/FairValueCard";
import ReportCard from "../components/ReportCard";
import { getAsset, getOrFetchAsset, getQuote, refreshAsset, resolveSymbol } from "../api/assets";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";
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
    labelKey: "ratioCurrent",
    format: (v) => `${formatNumber(v)}x`,
  },
  "Debt-to-Equity": {
    labelKey: "ratioDebt",
    format: (v) => `${formatNumber(v)}x`,
  },
  "Net Profit Margin": {
    labelKey: "ratioMargin",
    format: (v) => `${formatNumber(v * 100)}%`,
  },
};

const RISK_DISPLAY = {
  Low: { labelKey: "riskLow", className: "bg-green-500/15 text-green-300 border-green-400/30" },
  Medium: { labelKey: "riskMedium", className: "bg-yellow-500/15 text-yellow-300 border-yellow-400/30" },
  High: { labelKey: "riskHigh", className: "bg-red-500/15 text-red-300 border-red-400/30" },
};

function RiskBadge({ risk }) {
  const { t } = useLang();
  const display = RISK_DISPLAY[risk] || { className: "bg-basira-cream/10 text-basira-cream-dim" };
  return (
    <span className={`text-xs px-2.5 py-1 rounded-full border font-semibold ${display.className}`}>
      {display.labelKey ? t(display.labelKey) : risk}
    </span>
  );
}

// UC03 (news-sentiment half) - thresholds mirror news_engine.py's own
// BULLISH_THRESHOLD/BEARISH_THRESHOLD so the badge always agrees with
// whether that article became a strength/risk bullet on the thesis card.
function sentimentBadge(score) {
  if (score === null || score === undefined) {
    return { labelKey: "sentUnscored", className: "bg-basira-cream/10 text-basira-cream-dim border-basira-cream/20" };
  }
  if (score >= 0.15) {
    return { labelKey: "sentPositive", className: "bg-green-500/15 text-green-300 border-green-400/30" };
  }
  if (score <= -0.15) {
    return { labelKey: "sentNegative", className: "bg-red-500/15 text-red-300 border-red-400/30" };
  }
  return { labelKey: "sentNeutral", className: "bg-basira-cream/10 text-basira-cream-dim border-basira-cream/20" };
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
  const { t, lang } = useLang();
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const suppressSuggest = useRef(false);
  const inflightSearch = useRef("");
  const [asset, setAsset] = useState(null);
  const [quote, setQuote] = useState(null); // current price on paid data plans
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
    const fromUrl = searchParams.get("ticker");
    if (fromUrl) {
      suppressSuggest.current = true;
      setQuery(fromUrl.toUpperCase());
      runSearch(fromUrl.toUpperCase(), { resolve: false });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // The language toggle should also flip the generated explanations (they
  // come from the server), so re-read the open asset in the new language.
  useEffect(() => {
    if (!asset) return;
    getAsset(asset.ticker, lang)
      .then(setAsset)
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  // Autocomplete: as the person types a name, offer matching tickers (the
  // server answers these from its own list - no Alpha Vantage quota used).
  useEffect(() => {
    if (suppressSuggest.current) {
      suppressSuggest.current = false;
      return undefined;
    }
    const text = query.trim();
    if (text.length < 2) {
      setSuggestions([]);
      return undefined;
    }
    const timer = setTimeout(() => {
      resolveSymbol(text, false)
        .then(setSuggestions)
        .catch(() => setSuggestions([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);

  function _describeError(err) {
    // 502 from our backend means Alpha Vantage itself rejected the ticker
    // or no API key is configured yet - surface that message directly
    // rather than a generic "something went wrong".
    const detail = err.response?.data?.detail || "";
    if (detail.includes("No Alpha Vantage API key configured")) {
      return t("errNoKey");
    }
    if (detail.toLowerCase().includes("rate limit") || detail.toLowerCase().includes("spreading out")) {
      return t("errRateLimit");
    }
    return detail || t("errTryAgain");
  }

  function handleSearch(e) {
    e.preventDefault();
    runSearch(query.trim());
  }

  function pickSuggestion(ticker) {
    suppressSuggest.current = true;
    setQuery(ticker);
    setSuggestions([]);
    runSearch(ticker, { resolve: false });
  }

  // `input` can be a ticker ("AAPL") or a company name ("apple", "ابل").
  // Names are resolved to a ticker first; if nothing matches we fall back to
  // treating the text itself as a ticker, so unlisted tickers still work.
  async function runSearch(input, { resolve = true } = {}) {
    if (!input) return;
    // React StrictMode (dev) runs effects twice; never fire the same search
    // twice in parallel - it would double the provider calls.
    if (inflightSearch.current === input) return;
    inflightSearch.current = input;

    setLoading(true);
    setError("");
    setAsset(null);
    setSuggestions([]);
    let resolved = false;
    try {
      let ticker = input.toUpperCase();
      if (resolve) {
        const matches = await resolveSymbol(input, true).catch(() => []);
        if (matches.length > 0) {
          ticker = matches[0].ticker;
          resolved = true;
          suppressSuggest.current = true;
          setQuery(ticker);
        }
      }
      const data = await getOrFetchAsset(ticker, lang);
      setAsset(data);
    } catch (err) {
      const unknownName = !resolved && /\s|[^A-Za-z.-]/.test(input);
      setError(unknownName ? t("notFoundTicker") : _describeError(err));
    } finally {
      setLoading(false);
      inflightSearch.current = "";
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
        setError(t("errWatchUpdate"));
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
      const data = await refreshAsset(asset.ticker, lang);
      setAsset(data);
    } catch (err) {
      setError(_describeError(err));
    } finally {
      setRefreshing(false);
    }
  }

  // Current quote (paid Alpha Vantage plans): loaded with the stock and
  // refreshed every minute while the page is open and visible.
  const quoteTicker = asset && asset.currency !== "SAR" ? asset.ticker : null;
  useEffect(() => {
    setQuote(null);
    if (!quoteTicker) return undefined;
    let alive = true;
    const load = () => {
      if (document.hidden) return;
      getQuote(quoteTicker)
        .then((body) => alive && setQuote(body.available ? body.quote : null))
        .catch(() => {});
    };
    load();
    const timer = setInterval(load, 60000);
    return () => { alive = false; clearInterval(timer); };
  }, [quoteTicker]);

  const latestPrice = asset?.prices?.[0];
  const prevPrice = asset?.prices?.[1];
  const dayChange = latestPrice && prevPrice && prevPrice.close_price ? ((latestPrice.close_price - prevPrice.close_price) / prevPrice.close_price) * 100 : null;
  const latestStatement = asset?.financial_statements?.[0];
  const stats = asset?.key_stats;
  // How old the stored price is, in days (weekends and holidays make 1-3 days normal).
  const priceAgeDays = latestPrice ? Math.floor((Date.now() - new Date(`${latestPrice.date}T00:00:00Z`).getTime()) / 86400000) : null;
  const thesis = asset?.investment_thesis;
  const ratios = asset?.financial_ratios || [];
  const newsArticles = asset?.news_articles || [];

  return (
    <div className="max-w-5xl mx-auto px-6 py-12">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <h1 className="text-3xl font-bold mb-2">{t("welcome", { name: user?.full_name })}</h1>
        <p className="text-basira-cream-dim mb-8">{t("searchHint")}</p>

        <form onSubmit={handleSearch} className="flex flex-wrap gap-3 mb-8">
          <div className="relative flex-1 min-w-[220px]">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("searchPlaceholder")}
              autoComplete="off"
              className="w-full rounded-xl bg-basira-navy-light border border-basira-cream/20 px-4 py-3 text-basira-cream placeholder:text-basira-cream-dim/60 focus:outline-none focus:border-basira-cream/50"
              dir="auto"
            />
            {suggestions.length > 0 && (
              <ul
                className="absolute z-20 mt-1 w-full rounded-xl border border-basira-cream/20 bg-basira-navy-light shadow-xl overflow-hidden"
                role="listbox"
                aria-label={t("suggestions")}
              >
                {suggestions.map((s) => (
                  <li key={s.ticker}>
                    <button
                      type="button"
                      onClick={() => pickSuggestion(s.ticker)}
                      className="w-full flex items-center justify-between gap-3 px-4 py-2.5 text-sm hover:bg-basira-cream/10 transition-colors text-start"
                    >
                      <span dir="ltr" className="text-basira-cream-dim truncate">{s.name}</span>
                      <span dir="ltr" className="font-bold">{s.ticker}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-8 py-3 rounded-xl bg-basira-cream text-basira-navy font-bold hover:opacity-90 transition-opacity disabled:opacity-50"
          >
            {loading ? t("searching") : t("searchBtn")}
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
              <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-6 sm:p-8 space-y-5">
                <div className="flex items-start justify-between gap-4 flex-wrap">
                  <div className="min-w-0">
                    <div className="flex items-center gap-3 flex-wrap">
                      <h2 className="text-3xl font-black tracking-tight" dir="ltr">{asset.asset_name || asset.ticker}</h2>
                      <span dir="ltr" className="px-2.5 py-1 rounded-lg bg-basira-cream/10 text-sm font-bold">{asset.ticker}</span>
                    </div>
                    <p className="text-sm text-basira-cream-dim/70 mt-1">
                      {[asset.sector, asset.exchange].filter(Boolean).join(" · ") || "—"}
                    </p>
                    {asset.ceo && (
                      <p className="text-sm text-basira-cream-dim mt-1.5">
                        {t("ceoLabel")}{" "}
                        <span className="font-bold text-basira-cream" dir="auto">
                          {lang === "ar" && asset.ceo.name_ar ? asset.ceo.name_ar : asset.ceo.name}
                        </span>
                        {asset.ceo.since && <span> · {t("ceoSince", { year: asset.ceo.since })}</span>}
                        {asset.ceo.source_url && (
                          <a href={asset.ceo.source_url} target="_blank" rel="noopener noreferrer" className="ms-2 text-xs text-basira-gold hover:underline">
                            {t("ceoSource")}
                          </a>
                        )}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={handleToggleWatch}
                      disabled={watchBusy}
                      title={watched.has(asset.ticker) ? t("watchIn") : t("watchAdd")}
                      aria-label={watched.has(asset.ticker) ? t("watchIn") : t("watchAdd")}
                      aria-pressed={watched.has(asset.ticker)}
                      className={`w-11 h-11 rounded-xl border grid place-items-center transition-all disabled:opacity-50 hover:-translate-y-0.5 ${
                        watched.has(asset.ticker)
                          ? "border-yellow-400/40 text-yellow-300 bg-yellow-500/10"
                          : "border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10"
                      }`}
                    >
                      <StarIcon filled={watched.has(asset.ticker)} />
                    </button>
                    <button
                      type="button"
                      onClick={handleForceRefresh}
                      disabled={refreshing}
                      title={t("refreshTitle")}
                      aria-label={t("refresh")}
                      className="w-11 h-11 rounded-xl border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 grid place-items-center transition-colors disabled:opacity-50"
                    >
                      <RefreshIcon spinning={refreshing} />
                    </button>
                  </div>
                </div>

                {(quote || latestPrice) && (
                  <div dir="ltr" className="flex items-baseline gap-3 flex-wrap">
                    <span className="text-5xl font-black tracking-tight">{formatNumber(quote ? quote.price : latestPrice.close_price)}</span>
                    <span className="text-lg text-basira-cream-dim font-semibold">{asset.currency || "USD"}</span>
                    {(quote ? quote.change_pct : dayChange) != null && (() => {
                      const ch = quote ? quote.change_pct : dayChange;
                      return (
                        <span className={`text-base font-bold ${ch >= 0 ? "text-green-400" : "text-red-400"}`}>
                          {ch >= 0 ? "▲" : "▼"} {Math.abs(ch).toFixed(2)}%
                        </span>
                      );
                    })()}
                  </div>
                )}
                {quote ? (
                  <div className="space-y-1 text-xs text-basira-cream-dim">
                    <p>
                      <Term id="price">{t(`quoteMode_${quote.mode}`)}</Term>
                      {quote.mode === "end_of_day" && <>{" "}<b dir="ltr" className="text-basira-cream">{quote.latest_trading_day}</b></>}
                      {" · "}{t("asOfSource")} {quote.source}
                      {" · "}{t("quoteUpdated")} <span dir="ltr">{new Date(quote.fetched_at).toLocaleTimeString(lang === "en" ? "en-US" : "ar-SA", { hour: "2-digit", minute: "2-digit" })}</span>
                    </p>
                    {latestPrice && (
                      <p>{t("quoteChartNote", { date: latestPrice.date })}</p>
                    )}
                  </div>
                ) : latestPrice && (
                  <div className="space-y-1 text-xs text-basira-cream-dim">
                    <p>
                      <Term id="price">{t("asOfClose")}</Term>{" "}
                      <b dir="ltr" className="text-basira-cream">{latestPrice.date}</b>
                      {asset.price_source && <> · {t("asOfSource")} {asset.price_source}</>}
                      {" · "}{t("asOfNotLive")}
                    </p>
                    {priceAgeDays !== null && priceAgeDays > 4 && (
                      <p className="text-amber-300" role="status">{t("asOfStale", { n: priceAgeDays })}</p>
                    )}
                  </div>
                )}
              </div>

              <PriceHistoryChart
                ticker={asset.ticker}
                currency={asset.currency}
                valuation={asset.valuation}
                shares={asset.shares_outstanding}
              />

              {/* UC03 - the XAI thesis (ratio + news evidence) and the AI brief,
                  as one report. */}
              <ReportCard ticker={asset.ticker} thesis={thesis} available={asset.ai_available} />

              <FairValueCard valuation={asset.valuation} currency={asset.currency} />

              <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8 space-y-6">
                {latestPrice ? (
                  <>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                    <Stat term="high" label={t("high")} value={formatMoney(latestPrice.high_price, asset.currency)} />
                    <Stat term="low" label={t("low")} value={formatMoney(latestPrice.low_price, asset.currency)} />
                    <Stat term="volume" label={t("volume")} value={formatNumber(latestPrice.volume)} />
                  </div>
                  {stats && (
                    <div>
                      <h3 className="font-bold mb-3">{t("keyStatsTitle")}</h3>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                        <Stat term="pe" label={t("statPe")} value={stats.pe_ratio == null ? "—" : `${formatNumber(stats.pe_ratio)}x`}
                          note={stats.pe_ratio == null && stats.eps != null && stats.eps <= 0 ? t("statPeLoss") : null} />
                        <Stat term="eps" label={t("statEps")} value={stats.eps == null ? "—" : formatMoney(stats.eps, asset.currency)} />
                        <Stat term="dividend" label={t("statDividend")} value={stats.dividend_per_share == null ? "—" : formatMoney(stats.dividend_per_share, asset.currency)}
                          note={stats.dividend_per_share === 0 ? t("statNoDividend") : null} />
                        <Stat term="dividendYield" label={t("statYield")} value={stats.dividend_yield_pct == null ? "—" : `${stats.dividend_yield_pct.toFixed(2)}%`} />
                      </div>
                      <p className="text-[11px] text-basira-cream-dim/80 mt-2">{t("keyStatsNote", { date: latestPrice.date })}</p>
                    </div>
                  )}
                  </>
                ) : (
                  <p className="text-basira-cream-dim">{t("noPrices")}</p>
                )}

                {latestStatement && (
                  <div className="border-t border-basira-cream/10 pt-6">
                    <h3 className="font-bold mb-3">{asset.currency === "SAR"
                        ? t("latestStatementsAnnual", { year: latestStatement.year })
                        : t("latestStatements", { year: latestStatement.year, quarter: latestStatement.quarter })}</h3>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                      <Stat term="revenue" label={t("revenue")} value={formatMoney(latestStatement.revenue, asset.currency)} />
                      <Stat term="netIncome" label={t("netIncome")} value={formatMoney(latestStatement.net_income, asset.currency)} />
                      <Stat term="totalDebt" label={t("totalDebt")} value={formatMoney(latestStatement.total_debt, asset.currency)} />
                      <Stat term="totalEquity" label={t("totalEquity")} value={formatMoney(latestStatement.total_equity, asset.currency)} />
                    </div>
                  </div>
                )}

                {ratios.length > 0 && (
                  <div className="border-t border-basira-cream/10 pt-6">
                    <h3 className="font-bold mb-3">{t("ratiosTitle")}</h3>
                    <div className="space-y-3">
                      {ratios.map((ratio) => {
                        const display = RATIO_DISPLAY[ratio.ratio_name] || {
                          labelKey: null,
                          format: formatNumber,
                        };
                        return (
                          <div key={ratio.ratio_name} className="rounded-xl bg-basira-navy px-4 py-3">
                            <div className="flex items-center justify-between gap-3 mb-1.5">
                              <div className="flex items-center gap-2">
                                <Term id={ratio.ratio_name} className="font-semibold text-sm">{display.labelKey ? t(display.labelKey) : ratio.ratio_name}</Term>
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
                    <h3 className="font-bold mb-3"><Term id="sentiment">{t("newsTitle")}</Term></h3>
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
                              <span dir="auto" className="block font-semibold text-sm leading-relaxed">{article.headline}</span>
                              <span
                                className={`shrink-0 text-xs px-2.5 py-1 rounded-full border font-semibold ${display.className}`}
                              >
                                {t(display.labelKey)}
                              </span>
                            </div>
                            <p className="text-xs text-basira-cream-dim/70" dir="auto">
                              {article.source} · {formatNewsDate(article.publish_date)}
                              {article.sentiment_method === "ai" && <span className="ms-2 text-basira-gold">✦ {t("newsAiScored")}</span>}
                            </p>
                          </a>
                        );
                      })}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-basira-cream-dim/50">{t("noNews")}</p>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {!asset && !error && !loading && (
          <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8">
            <p className="text-basira-cream-dim leading-relaxed">
              {t("dashEmpty")}
            </p>
          </div>
        )}
      </motion.div>
    </div>
  );
}

function StarIcon({ filled }) {
  return (
    <svg viewBox="0 0 24 24" className="w-5 h-5" fill={filled ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
      <path d="m12 3.5 2.6 5.3 5.9.9-4.2 4.1 1 5.8L12 16.9 6.7 19.6l1-5.8-4.2-4.1 5.9-.9L12 3.5Z" />
    </svg>
  );
}

function RefreshIcon({ spinning }) {
  return (
    <svg viewBox="0 0 24 24" className={`w-5 h-5 ${spinning ? "animate-spin" : ""}`} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" />
    </svg>
  );
}

function Stat({ label, value, term, note }) {
  return (
    <div className="rounded-xl bg-basira-navy px-4 py-3">
      <p className="text-xs text-basira-cream-dim mb-1">{term ? <Term id={term}>{label}</Term> : label}</p>
      <p className="font-bold" dir="ltr">
        {value}
      </p>
      {note && <p className="text-[11px] text-basira-cream-dim mt-1">{note}</p>}
    </div>
  );
}
