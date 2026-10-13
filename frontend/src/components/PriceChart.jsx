import { useState } from "react";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";

// Simple dependency-free line chart of closing prices (inline SVG).
// `prices` arrives newest-first from the API; we reverse to draw oldest -> newest.
const W = 640;
const H = 220;
const PAD = { top: 16, right: 12, bottom: 28, left: 52 };

export default function PriceChart({ prices, currency = "USD" }) {
  const { t } = useLang();
  const [hover, setHover] = useState(null);
  const points = [...(prices || [])].reverse();
  if (points.length < 2) return null;

  const closes = points.map((p) => p.close_price);
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;

  const x = (i) => PAD.left + (i / (points.length - 1)) * innerW;
  const y = (v) => PAD.top + (1 - (v - min) / span) * innerH;

  const line = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(p.close_price).toFixed(1)}`).join(" ");
  const area = `${line} L${x(points.length - 1).toFixed(1)},${H - PAD.bottom} L${x(0).toFixed(1)},${H - PAD.bottom} Z`;

  const first = closes[0];
  const last = closes[closes.length - 1];
  const change = ((last - first) / first) * 100;
  const up = change >= 0;
  const color = up ? "#4ade80" : "#f87171";

  const yTicks = [min, (min + max) / 2, max];
  const fmtDate = (d) => String(d).slice(5); // MM-DD

  function handleMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    const i = Math.round(((px - PAD.left) / innerW) * (points.length - 1));
    setHover(Math.max(0, Math.min(points.length - 1, i)));
  }

  const hp = hover !== null ? points[hover] : null;

  return (
    <div dir="ltr" className="rounded-xl border border-basira-cream/10 p-4">
      <div className="flex items-baseline justify-between mb-2 text-sm">
        <span className="text-basira-cream-dim">
          {hp ? `${hp.date} · ${formatMoney(hp.close_price, currency)}` : t("chartLastDays", { n: points.length })}
        </span>
        <span style={{ color }} className="font-semibold">
          {up ? "▲" : "▼"} {Math.abs(change).toFixed(2)}%
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-auto"
        onMouseMove={handleMove}
        onMouseLeave={() => setHover(null)}
        role="img"
        aria-label={t("chartLabel")}
      >
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="currentColor" strokeOpacity="0.12" />
            <text x={PAD.left - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="currentColor" fillOpacity="0.6">
              {t.toFixed(0)}
            </text>
          </g>
        ))}
        <path d={area} fill={color} fillOpacity="0.12" />
        <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
        <text x={PAD.left} y={H - 8} fontSize="11" fill="currentColor" fillOpacity="0.6">{fmtDate(points[0].date)}</text>
        <text x={W - PAD.right} y={H - 8} textAnchor="end" fontSize="11" fill="currentColor" fillOpacity="0.6">
          {fmtDate(points[points.length - 1].date)}
        </text>
        {hp && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={H - PAD.bottom} stroke="currentColor" strokeOpacity="0.3" />
            <circle cx={x(hover)} cy={y(hp.close_price)} r="4" fill={color} />
          </g>
        )}
      </svg>
    </div>
  );
}
