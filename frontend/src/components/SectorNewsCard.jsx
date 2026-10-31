import { useEffect, useState } from "react";
import { getMarketNews } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import NewsList from "./NewsList";

// World news with a filter per industry: tap "Energy" to see only the
// headlines that touch energy companies, etc.
export default function SectorNewsCard() {
  const { t, lang } = useLang();
  const [sector, setSector] = useState(null);
  const [data, setData] = useState(null);

  useEffect(() => {
    let alive = true;
    setData((d) => (d ? { ...d, loading: true } : null));
    getMarketNews(sector, lang)
      .then((d) => alive && setData(d))
      .catch(() => alive && setData({ sectors: [], items: [], failed: true }));
    return () => {
      alive = false;
    };
  }, [sector, lang]);

  const chip = (key, label, count) => (
    <button
      key={key || "all"}
      onClick={() => setSector(key)}
      className={`shrink-0 px-3 py-1.5 rounded-full text-xs font-bold border transition-colors ${
        sector === key ? "bg-basira-gold/20 text-basira-gold border-basira-gold/40" : "border-basira-cream/15 text-basira-cream-dim hover:text-basira-cream"
      }`}
    >
      {label}
      {count != null && <span className="opacity-60 ms-1">{count}</span>}
    </button>
  );

  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-4">
      <h2 className="text-xl font-black">{t("sectorNewsTitle")}</h2>
      <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
        {chip(null, t("sectorAll"))}
        {(data?.sectors || []).map((s) => chip(s.key, s.label, s.count))}
      </div>
      {data === null ? (
        <div className="space-y-2">{[90, 70, 80].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}</div>
      ) : (
        <div className={data.loading ? "opacity-50 transition-opacity" : ""}>
          <NewsList items={(data.items || []).slice(0, 12)} emptyText={data.failed ? t("newsLoadFailed") : t("sectorEmpty")} />
        </div>
      )}
    </article>
  );
}
