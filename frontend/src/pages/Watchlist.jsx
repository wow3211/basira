import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { getWatchlist, removeFromWatchlist } from "../api/watchlist";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";

function formatDate(value) {
  try {
    return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value));
  } catch {
    return "—";
  }
}

// UC06 - the user's saved assets. Clicking a row opens that stock on the
// dashboard (via ?ticker=), so the watchlist is a shortcut, not a dead end.
export default function Watchlist() {
  const { t } = useLang();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    getWatchlist()
      .then(setItems)
      .catch(() => setError(t("wlErrLoad")));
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
    <div className="max-w-4xl mx-auto px-6 py-16">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <h1 className="text-3xl font-bold mb-2">{t("wlTitle")}</h1>
        <p className="text-basira-cream-dim mb-8">{t("wlSub")}</p>

        {error && (
          <div className="rounded-xl border border-red-400/30 bg-red-500/10 text-red-200 p-4 mb-6">{error}</div>
        )}

        {items === null && !error && <p className="text-basira-cream-dim">{t("wlLoading")}</p>}

        {items && items.length === 0 && (
          <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8">
            <p className="text-basira-cream-dim leading-relaxed">
              {t("wlEmptyA")} <Link to="/dashboard" className="underline">{t("wlEmptyLink")}</Link> {t("wlEmptyB")}
            </p>
          </div>
        )}

        <div className="space-y-3">
          {items?.map((item) => (
            <div
              key={item.ticker}
              className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-5 flex items-center justify-between gap-4 flex-wrap"
            >
              <Link to={`/dashboard?ticker=${encodeURIComponent(item.ticker)}`} className="flex-1 min-w-[200px]">
                <div className="flex items-baseline gap-3 flex-wrap">
                  <span className="text-xl font-bold" dir="ltr">
                    {item.ticker}
                  </span>
                  <span dir="ltr" className="text-basira-cream-dim text-sm">{item.asset_name}</span>
                </div>
                <p className="text-xs text-basira-cream-dim/70 mt-1">
                  {[item.sector, item.exchange].filter(Boolean).join(" · ") || "—"} · {t("wlAdded")} {formatDate(item.date_added)}
                </p>
              </Link>
              <div className="text-end" dir="ltr">
                <p className="font-bold">{item.latest_close !== null ? formatMoney(item.latest_close, item.currency) : "—"}</p>
                <p className="text-xs text-basira-cream-dim/70">{item.latest_price_date || ""}</p>
              </div>
              <button
                onClick={() => handleRemove(item.ticker)}
                disabled={busy === item.ticker}
                className="text-xs px-3 py-2 rounded-lg border border-red-400/30 text-red-300 hover:bg-red-500/10 transition-colors disabled:opacity-50"
              >
                {busy === item.ticker ? "..." : t("wlDelete")}
              </button>
            </div>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
