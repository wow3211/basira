import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getWatchlistNews } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import NewsList from "./NewsList";

// "News for my industries": the watchlist grouped by industry, each with
// its stocks and the latest world headlines for that industry.
export default function WatchlistSectorNews({ compact = false }) {
  const { t, lang } = useLang();
  const [groups, setGroups] = useState(null);

  useEffect(() => {
    getWatchlistNews(lang).then(setGroups).catch(() => setGroups({ failed: true }));
  }, [lang]);

  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-4">
      <div>
        <h2 className="text-xl font-black">{t("wlSectorTitle")}</h2>
        <p className="text-xs text-basira-cream-dim mt-1">{t("wlSectorSub")}</p>
      </div>
      {groups === null && <div className="h-16 rounded-xl bg-basira-cream/5 animate-pulse" />}
      {groups?.failed && <p className="text-sm text-red-300 leading-7">{t("newsLoadFailed")}</p>}
      {Array.isArray(groups) && groups.length === 0 && <p className="text-sm text-basira-cream-dim leading-7">{t("homeWatchEmpty")}</p>}
      {Array.isArray(groups) && groups.map((g) => (
        <section key={g.key} className="rounded-xl bg-basira-navy/60 p-4 space-y-2">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <h3 className="font-black text-basira-gold">{g.label}</h3>
            <div className="flex gap-1.5 flex-wrap">
              {g.stocks.map((s) => (
                <Link key={s.ticker} to={`/dashboard?ticker=${encodeURIComponent(s.ticker)}`} dir="ltr"
                  className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-basira-cream/10 hover:bg-basira-gold/20 hover:text-basira-gold">
                  {s.ticker}
                </Link>
              ))}
            </div>
          </div>
          <NewsList items={compact ? g.items.slice(0, 2) : g.items} emptyText={t("wlSectorEmpty")} />
        </section>
      ))}
    </article>
  );
}
