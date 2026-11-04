import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getSearchReport } from "../api/admin";
import { useLang } from "../i18n/LanguageContext";

const fmt = (n) => (n ?? 0).toLocaleString("en-US");

function Tile({ label, value, note, noteTone }) {
  return (
    <div className="rounded-2xl basira-glass p-4">
      <p className="text-xs text-basira-cream-dim">{label}</p>
      <p className="text-3xl font-black mt-1 tabular-nums" dir="ltr">{value}</p>
      {note && <p className={`text-xs mt-1 ${noteTone || "text-basira-cream-dim"}`} dir="auto">{note}</p>}
    </div>
  );
}

// Searches per day: one series, so no legend; crosshair + tooltip on hover.
function DailyChart({ daily, t }) {
  const [hover, setHover] = useState(null);
  const ref = useRef(null);
  const W = 640, H = 180, P = { l: 32, r: 12, t: 12, b: 24 };
  const max = Math.max(1, ...daily.map((d) => d.count));
  const step = Math.max(1, Math.ceil(max / 4));
  const top = step * Math.ceil(max / step);
  const x = (i) => P.l + (i / Math.max(1, daily.length - 1)) * (W - P.l - P.r);
  const y = (v) => H - P.b - (v / top) * (H - P.t - P.b);
  const line = daily.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(d.count)}`).join("");
  const area = `${line}L${x(daily.length - 1)},${y(0)}L${x(0)},${y(0)}Z`;
  const ticks = Array.from({ length: top / step + 1 }, (_, i) => i * step);
  const labelEvery = Math.ceil(daily.length / 6);

  function move(e) {
    const box = ref.current.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const i = Math.round(((px - P.l) / (W - P.l - P.r)) * (daily.length - 1));
    setHover(Math.min(daily.length - 1, Math.max(0, i)));
  }

  return (
    <div className="relative" dir="ltr">
      <svg ref={ref} viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label={t("insDaily")}
        onMouseMove={move} onMouseLeave={() => setHover(null)}>
        {ticks.map((v) => (
          <g key={v}>
            <line x1={P.l} x2={W - P.r} y1={y(v)} y2={y(v)} stroke="currentColor" className="text-basira-cream/10" />
            <text x={P.l - 6} y={y(v) + 4} textAnchor="end" fontSize="10" className="fill-basira-cream-dim">{v}</text>
          </g>
        ))}
        {daily.map((d, i) => i % labelEvery === 0 && (
          <text key={d.date} x={x(i)} y={H - 6} textAnchor="middle" fontSize="10" className="fill-basira-cream-dim">{d.date.slice(5)}</text>
        ))}
        <path d={area} fill="var(--chart-line)" fillOpacity="0.12" />
        <path d={line} fill="none" stroke="var(--chart-line)" strokeWidth="2" strokeLinejoin="round" />
        {hover !== null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={P.t} y2={H - P.b} stroke="currentColor" className="text-basira-cream/30" />
            <circle cx={x(hover)} cy={y(daily[hover].count)} r="4.5" fill="var(--chart-line)" stroke="rgb(var(--basira-navy-light))" strokeWidth="2" />
          </g>
        )}
      </svg>
      {hover !== null && (
        <div className="absolute top-0 pointer-events-none rounded-lg bg-basira-navy border border-basira-cream/15 px-2.5 py-1.5 text-xs shadow-basira"
          style={{ left: `${(x(hover) / W) * 100}%`, transform: `translateX(${hover > daily.length / 2 ? "-105%" : "5%"})` }}>
          <b>{daily[hover].date}</b> · {t("insLookupsN", { n: daily[hover].count })}
        </div>
      )}
    </div>
  );
}

function TopStocks({ rows, t }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <>
    <div className="flex gap-4 text-xs text-basira-cream-dim">
      <span className="flex items-center gap-1.5"><i className="w-2.5 h-2.5 rounded-sm" style={{ background: "var(--chart-us)" }} />{t("insUS")}</span>
      <span className="flex items-center gap-1.5"><i className="w-2.5 h-2.5 rounded-sm" style={{ background: "var(--chart-saudi)" }} />{t("insSaudi")}</span>
    </div>
    <ol className="space-y-2">
      {rows.map((r, i) => (
        <li key={r.ticker}>
          <Link to={`/dashboard?ticker=${encodeURIComponent(r.ticker)}`} className="group block rounded-lg px-2 py-1.5 hover:bg-basira-cream/5"
            title={t("insTopTip", { count: r.count, users: r.users, last: r.last.replace("T", " ") })}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="min-w-0 truncate">
                <span className="text-basira-cream-dim tabular-nums me-2">{i + 1}</span>
                <b dir="ltr" className="group-hover:text-basira-gold">{r.ticker}</b>
                {r.name !== r.ticker && <span className="text-basira-cream-dim text-xs ms-2" dir="ltr">{r.name}</span>}
              </span>
              <span className="shrink-0 tabular-nums text-xs text-basira-cream-dim">
                <b className="text-basira-cream text-sm">{fmt(r.count)}</b> · {t("insUsersN", { n: r.users })}
              </span>
            </div>
            <div className="mt-1 h-2 rounded-full bg-basira-cream/5 overflow-hidden">
              <div className="h-full rounded-full" style={{ width: `${(r.count / max) * 100}%`, background: r.market === "saudi" ? "var(--chart-saudi)" : "var(--chart-us)" }} />
            </div>
          </Link>
        </li>
      ))}
    </ol>
    </>
  );
}

function MarketSplit({ markets, t }) {
  const total = markets.us + markets.saudi;
  if (!total) return null;
  const us = (markets.us / total) * 100;
  return (
    <div className="space-y-2">
      <div className="flex h-3 rounded-full overflow-hidden gap-[2px]" dir="ltr" role="img" aria-label={t("insMarkets")}>
        {markets.us > 0 && <div style={{ width: `${us}%`, background: "var(--chart-us)" }} title={`${t("insUS")}: ${markets.us}`} />}
        {markets.saudi > 0 && <div style={{ width: `${100 - us}%`, background: "var(--chart-saudi)" }} title={`${t("insSaudi")}: ${markets.saudi}`} />}
      </div>
      <div className="flex flex-wrap gap-4 text-xs">
        <span className="flex items-center gap-1.5"><i className="w-2.5 h-2.5 rounded-sm" style={{ background: "var(--chart-us)" }} />{t("insUS")} <b className="tabular-nums">{fmt(markets.us)}</b> ({us.toFixed(0)}%)</span>
        <span className="flex items-center gap-1.5"><i className="w-2.5 h-2.5 rounded-sm" style={{ background: "var(--chart-saudi)" }} />{t("insSaudi")} <b className="tabular-nums">{fmt(markets.saudi)}</b> ({(100 - us).toFixed(0)}%)</span>
      </div>
    </div>
  );
}

// Admin search report: which stocks users look up most, when, and what they
// searched for without finding it.
export default function SearchInsights() {
  const { t } = useLang();
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    getSearchReport(days).then(setData).catch(() => setError(t("aiError")));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [days]);

  const change = data?.totals.change_pct;
  const changeNote = useMemo(() => {
    if (change === null || change === undefined) return t("insNoPrev");
    return t("insVsPrev", { pct: `${change > 0 ? "+" : ""}${change.toFixed(0)}%` });
  }, [change, t]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-basira-cream-dim">{t("insIntro")}</p>
        <div className="flex gap-1 rounded-xl border border-basira-cream/15 p-1">
          {[7, 30, 90].map((d) => (
            <button key={d} onClick={() => setDays(d)}
              className={`px-3 py-1.5 rounded-lg text-sm font-bold ${days === d ? "bg-basira-gold text-basira-ink" : "text-basira-cream-dim hover:bg-basira-cream/10"}`}>
              {t("insDays", { n: d })}
            </button>
          ))}
        </div>
      </div>
      {error && <p className="text-sm text-red-300">{error}</p>}
      {!data && !error && <div className="h-40 rounded-2xl bg-basira-cream/5 animate-pulse" />}

      {data && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <Tile label={t("insLookups")} value={fmt(data.totals.lookups)} note={changeNote}
              noteTone={change > 0 ? "text-emerald-300" : change < 0 ? "text-red-300" : undefined} />
            <Tile label={t("insStocks")} value={fmt(data.totals.stocks)} />
            <Tile label={t("insUsers")} value={fmt(data.totals.users)} />
            <Tile label={t("insMisses")} value={fmt(data.totals.not_found)} note={t("insOfQueries", { n: data.totals.queries })} />
          </div>

          {data.totals.lookups === 0 ? (
            <p className="rounded-2xl basira-glass p-6 text-sm text-basira-cream-dim">{t("insEmpty")}</p>
          ) : (
            <>
              <section className="rounded-2xl basira-glass p-5 space-y-3">
                <h3 className="font-black">{t("insDaily")}</h3>
                <DailyChart daily={data.daily} t={t} />
              </section>

              <div className="grid lg:grid-cols-5 gap-4">
                <section className="lg:col-span-3 rounded-2xl basira-glass p-5 space-y-3">
                  <h3 className="font-black">{t("insTop")}</h3>
                  <TopStocks rows={data.top_stocks} t={t} />
                </section>
                <div className="lg:col-span-2 space-y-4">
                  <section className="rounded-2xl basira-glass p-5 space-y-3">
                    <h3 className="font-black">{t("insMarkets")}</h3>
                    <MarketSplit markets={data.markets} t={t} />
                  </section>
                  <section className="rounded-2xl basira-glass p-5 space-y-2">
                    <h3 className="font-black">{t("insMissTitle")}</h3>
                    <p className="text-xs text-basira-cream-dim">{t("insMissHint")}</p>
                    {data.not_found.length === 0 ? <p className="text-sm text-basira-cream-dim">{t("insNone")}</p> : (
                      <ul className="text-sm divide-y divide-basira-cream/10">
                        {data.not_found.map((q) => (
                          <li key={q.query} className="flex justify-between py-1.5"><span dir="auto">{q.query}</span><b className="tabular-nums">{q.count}</b></li>
                        ))}
                      </ul>
                    )}
                  </section>
                  <section className="rounded-2xl basira-glass p-5 space-y-2">
                    <h3 className="font-black">{t("insWatched")}</h3>
                    {data.most_watched.length === 0 ? <p className="text-sm text-basira-cream-dim">{t("insNone")}</p> : (
                      <ul className="text-sm divide-y divide-basira-cream/10">
                        {data.most_watched.map((w) => (
                          <li key={w.ticker} className="flex justify-between py-1.5">
                            <span dir="ltr"><b>{w.ticker}</b> <span className="text-xs text-basira-cream-dim">{w.name}</span></span>
                            <b className="tabular-nums">{t("insUsersN", { n: w.count })}</b>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                </div>
              </div>
            </>
          )}
          <p className="text-[11px] text-basira-cream-dim">{t("insNote", { from: data.from, to: data.to })}</p>
        </>
      )}
    </div>
  );
}
