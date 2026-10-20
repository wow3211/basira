import { useEffect, useState } from "react";
import { getHistory } from "../api/assets";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";

const RANGES = ["3m", "6m", "1y", "5y", "max"];
const W = 760;
const H = 280;
const PAD = { top: 18, right: 14, bottom: 30, left: 56 };

function compact(value, currency) {
  if (!value) return "—";
  const unit = currency === "SAR" ? "SAR " : "$";
  if (value >= 1e12) return `${unit}${(value / 1e12).toFixed(2)}T`;
  if (value >= 1e9) return `${unit}${(value / 1e9).toFixed(1)}B`;
  return `${unit}${(value / 1e6).toFixed(0)}M`;
}

// Price over time with range buttons (3M ... since listing) and, optionally,
// today's fair-value range drawn as a band so the gap is visible at a glance.
export default function PriceHistoryChart({ ticker, currency = "USD", valuation, shares }) {
  const { t } = useLang();
  const [range, setRange] = useState("1y");
  const [data, setData] = useState(null);
  const [hover, setHover] = useState(null);
  const [showFair, setShowFair] = useState(true);

  useEffect(() => {
    let alive = true;
    setHover(null);
    getHistory(ticker, range)
      .then((d) => alive && setData(d))
      .catch(() => alive && setData({ points: [], available_ranges: [] }));
    return () => {
      alive = false;
    };
  }, [ticker, range]);

  const points = data?.points || [];
  const available = data?.available_ranges || RANGES;
  const fair = showFair && valuation && valuation.low != null ? valuation : null;

  let body = null;
  if (points.length >= 2) {
    const closes = points.map((p) => p.close);
    const values = fair ? [...closes, fair.low, fair.high] : closes;
    const min = Math.min(...values) * 0.97;
    const max = Math.max(...values) * 1.02;
    const span = max - min || 1;
    const innerW = W - PAD.left - PAD.right;
    const innerH = H - PAD.top - PAD.bottom;
    const x = (i) => PAD.left + (i / (points.length - 1)) * innerW;
    const y = (v) => PAD.top + (1 - (v - min) / span) * innerH;
    const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.close).toFixed(1)}`).join(" ");
    const area = `${line} L${x(points.length - 1)},${H - PAD.bottom} L${x(0)},${H - PAD.bottom} Z`;
    const change = ((closes[closes.length - 1] - closes[0]) / closes[0]) * 100;
    const color = change >= 0 ? "#4ade80" : "#f87171";
    const ticks = [min, (min + max) / 2, max];
    const long = range === "5y" || range === "max";
    const fmt = (d) => (long ? String(d).slice(0, 7) : String(d).slice(5));
    const hp = hover !== null ? points[hover] : null;

    const onMove = (e) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const px = ((e.clientX - rect.left) / rect.width) * W;
      const i = Math.round(((px - PAD.left) / innerW) * (points.length - 1));
      setHover(Math.max(0, Math.min(points.length - 1, i)));
    };

    body = (
      <>
        <div className="flex items-baseline justify-between gap-3 mb-2 text-sm flex-wrap">
          <span className="text-basira-cream-dim">
            {hp ? (
              <>
                {hp.date} · <b className="text-basira-cream">{formatMoney(hp.close, currency)}</b>
                {shares ? (
                  <>
                    {" · "}
                    <span dir="auto">{t("chartMcap")}</span> <bdi dir="ltr">{compact(hp.close * shares, currency)}</bdi>
                  </>
                ) : null}
              </>
            ) : (
              t(`chartRange_${range}`)
            )}
          </span>
          <span style={{ color }} className="font-bold">
            {change >= 0 ? "▲" : "▼"} {Math.abs(change).toFixed(1)}%
          </span>
        </div>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img" aria-label={t("chartLabel")}>
          {ticks.map((v) => (
            <g key={v}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(v)} y2={y(v)} stroke="currentColor" strokeOpacity="0.1" />
              <text x={PAD.left - 6} y={y(v) + 4} textAnchor="end" fontSize="11" fill="currentColor" fillOpacity="0.6">
                {v >= 1000 ? v.toFixed(0) : v.toFixed(v < 10 ? 2 : 0)}
              </text>
            </g>
          ))}
          {fair && (
            <g>
              <rect x={PAD.left} width={innerW} y={y(fair.high)} height={Math.max(2, y(fair.low) - y(fair.high))} fill="rgb(var(--basira-gold))" fillOpacity="0.14" />
              <line x1={PAD.left} x2={W - PAD.right} y1={y(fair.high)} y2={y(fair.high)} stroke="rgb(var(--basira-gold))" strokeDasharray="5 4" strokeOpacity="0.8" />
              <line x1={PAD.left} x2={W - PAD.right} y1={y(fair.low)} y2={y(fair.low)} stroke="rgb(var(--basira-gold))" strokeDasharray="5 4" strokeOpacity="0.8" />
              <text x={W - PAD.right - 4} y={y(fair.high) - 5} textAnchor="end" fontSize="11" fill="rgb(var(--basira-gold))">
                {t("chartFairBand")}
              </text>
            </g>
          )}
          <path d={area} fill={color} fillOpacity="0.1" />
          <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
          <text x={PAD.left} y={H - 8} fontSize="11" fill="currentColor" fillOpacity="0.6">{fmt(points[0].date)}</text>
          <text x={W - PAD.right} y={H - 8} textAnchor="end" fontSize="11" fill="currentColor" fillOpacity="0.6">{fmt(points[points.length - 1].date)}</text>
          {hp && (
            <g>
              <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={H - PAD.bottom} stroke="currentColor" strokeOpacity="0.3" />
              <circle cx={x(hover)} cy={y(hp.close)} r="4" fill={color} />
            </g>
          )}
        </svg>
      </>
    );
  }

  return (
    <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-5 sm:p-6">
      <div className="flex items-center justify-between gap-3 flex-wrap mb-4">
        <h2 className="text-lg font-bold">{t("chartTitle")}</h2>
        <div className="flex items-center gap-2 flex-wrap">
          {valuation && valuation.low != null && (
            <label className="flex items-center gap-1.5 text-xs text-basira-cream-dim cursor-pointer select-none">
              <input type="checkbox" checked={showFair} onChange={(e) => setShowFair(e.target.checked)} className="accent-[rgb(var(--basira-gold))]" />
              {t("chartShowFair")}
            </label>
          )}
          <div dir="ltr" className="flex rounded-xl bg-basira-navy p-1">
            {RANGES.map((r) => (
              <button
                key={r}
                onClick={() => setRange(r)}
                disabled={!available.includes(r)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold disabled:opacity-30 ${range === r ? "bg-basira-gold/20 text-basira-gold" : "text-basira-cream-dim hover:text-basira-cream"}`}
              >
                {t(`chartBtn_${r}`)}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div dir="ltr">
        {data === null && <div className="h-56 rounded-xl bg-basira-cream/5 animate-pulse" />}
        {data !== null && points.length < 2 && <p className="text-sm text-basira-cream-dim py-16 text-center" dir="auto">{t("noPrices")}</p>}
        {body}
      </div>
      {data && !available.includes("5y") && <p className="text-xs text-basira-cream-dim/70 mt-3">{t("chartLongSoon")}</p>}
    </div>
  );
}
