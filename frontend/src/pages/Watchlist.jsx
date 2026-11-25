import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { getWatchlist, removeFromWatchlist } from "../api/watchlist";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";
import WatchlistSectorNews from "../components/WatchlistSectorNews";

// UC06 - kept deliberately simple, like the lists on Google Finance/Yahoo:
// one row per stock (name, price) and a star to take it off. Clicking a row
// opens that stock on the dashboard.
export default function Watchlist() {
  const { t } = useLang();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    getWatchlist()
      .then(setItems)
      .catch(() => setError(t("wlErrLoad")));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleRemove(ticker) {
    setBusy(ticker);
    try {
      await removeFromWatchlist(ticker);
      setItems((prev) => prev.filter((i) => i.ticker !== ticker));
    } catch {
      setError(t("wlErrDelete"));
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-12">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <h1 className="text-3xl font-black mb-6">{t("wlTitle")}</h1>

        {error && <div className="rounded-xl border border-red-400/30 bg-red-500/10 text-red-200 p-4 mb-6">{error}</div>}
        {items === null && !error && <p className="text-basira-cream-dim">{t("wlLoading")}</p>}

        {items && items.length === 0 && (
          <p className="text-basira-cream-dim leading-relaxed py-10 text-center">
            {t("wlEmptyA")} <Link to="/dashboard" className="underline">{t("wlEmptyLink")}</Link> {t("wlEmptyB")}
          </p>
        )}

        {items && items.length > 0 && (
          <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light divide-y divide-basira-cream/10 overflow-hidden">
            {items.map((item) => (
              <div key={item.ticker} className="flex items-center gap-3 px-5 py-4 hover:bg-basira-cream/5 transition-colors">
                <Link to={`/dashboard?ticker=${encodeURIComponent(item.ticker)}`} className="flex-1 min-w-0 flex items-center justify-between gap-4">
                  <div className="min-w-0" dir="ltr">
                    <p className="font-bold truncate">{item.asset_name || item.ticker}</p>
                    <p className="text-xs text-basira-cream-dim">{item.ticker}</p>
                  </div>
                  <div className="shrink-0 text-end">
                    <p className="font-bold" dir="ltr">
                      {item.quote_price != null
                        ? formatMoney(item.quote_price, item.currency)
                        : item.latest_close !== null ? formatMoney(item.latest_close, item.currency) : "—"}
                      {item.quote_change_pct != null && (
                        <span className={`ms-2 text-xs ${item.quote_change_pct >= 0 ? "text-green-400" : "text-red-400"}`}>
                          {item.quote_change_pct >= 0 ? "▲" : "▼"} {Math.abs(item.quote_change_pct).toFixed(2)}%
                        </span>
                      )}
                    </p>
                    {item.quote_mode ? (
                      <p className="text-[11px] text-basira-cream-dim">{t(`quoteMode_${item.quote_mode}`)}</p>
                    ) : item.latest_price_date && (
                      <p className="text-[11px] text-basira-cream-dim">{t("asOfClose")} <span dir="ltr">{item.latest_price_date}</span></p>
                    )}
                  </div>
                </Link>
                <button
                  onClick={() => handleRemove(item.ticker)}
                  disabled={busy === item.ticker}
                  title={t("wlDelete")}
                  aria-label={t("wlDelete")}
                  className="w-9 h-9 shrink-0 rounded-lg text-yellow-300 hover:bg-yellow-500/10 grid place-items-center transition-colors disabled:opacity-50"
                >
                  <svg viewBox="0 0 24 24" className="w-5 h-5" fill="currentColor" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round"><path d="m12 3.5 2.6 5.3 5.9.9-4.2 4.1 1 5.8L12 16.9 6.7 19.6l1-5.8-4.2-4.1 5.9-.9L12 3.5Z" /></svg>
                </button>
              </div>
            ))}
          </div>
        )}
        {items && items.length > 0 && (
          <div className="mt-8">
            <WatchlistSectorNews />
          </div>
        )}
      </motion.div>
    </div>
  );
}
