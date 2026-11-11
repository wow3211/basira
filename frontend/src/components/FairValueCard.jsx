import { useState } from "react";
import { useLang } from "../i18n/LanguageContext";
import { formatMoney } from "../utils/money";

const VERDICT_STYLE = {
  undervalued: "bg-green-500/15 text-green-300 border-green-400/30",
  fair: "bg-basira-gold/15 text-basira-gold border-basira-gold/30",
  overvalued: "bg-red-500/15 text-red-300 border-red-400/30",
};

function pct(v) {
  return `${Math.abs(v).toFixed(0)}%`;
}

// Fair value from the company's reported financials (valuation_engine.py),
// shown as a range against the market price and the analysts' target.
export default function FairValueCard({ valuation, currency }) {
  const { t } = useLang();
  const [open, setOpen] = useState(false);
  if (!valuation) return null;

  const { low, high, mid, price, verdict, gap_pct: gap, analyst_target: target, target_gap_pct: targetGap } = valuation;
  const money = (v) => formatMoney(v, currency);

  if (mid === null || mid === undefined) {
    return (
      <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-6 sm:p-8">
        <h2 className="text-lg font-bold mb-2">{t("fvTitle")}</h2>
        <p className="text-sm text-basira-cream-dim leading-7">{t("fvInsufficient")}</p>
      </div>
    );
  }

  // Scale for the bar: everything we draw, with some padding.
  const points = [low, high, price, target].filter((v) => typeof v === "number");
  const min = Math.min(...points) * 0.85;
  const max = Math.max(...points) * 1.1;
  const pos = (v) => `${((v - min) / (max - min)) * 100}%`;

  let headline = t("fvFair");
  if (verdict === "undervalued") headline = t("fvUnder", { pct: pct(gap) });
  if (verdict === "overvalued") headline = t("fvOver", { pct: pct(gap) });

  return (
    <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-6 sm:p-8 space-y-6">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h2 className="text-lg font-bold">{t("fvTitle")}</h2>
          <p className="text-sm text-basira-cream-dim mt-1">{t("fvSub")}</p>
        </div>
        {VERDICT_STYLE[verdict] && (
          <span className={`text-xs px-3 py-1.5 rounded-full border font-bold ${VERDICT_STYLE[verdict]}`}>{t(`fvVerdict_${verdict}`)}</span>
        )}
      </div>

      <p className="text-xl font-black leading-8">{headline}</p>
      <p className="text-xs text-basira-cream-dim -mt-3">{t("fvNote")}</p>

      {/* Range bar (always left-to-right: low -> high values) */}
      <div dir="ltr" className="pt-8 pb-10">
        <div className="relative h-3 rounded-full bg-basira-cream/10">
          <div className="absolute inset-y-0 rounded-full bg-basira-gold/40" style={{ left: pos(low), width: `calc(${pos(high)} - ${pos(low)})` }} />
          {typeof price === "number" && (
            <div className="absolute -top-8 -translate-x-1/2 flex flex-col items-center" style={{ left: pos(price) }}>
              <span className="text-xs font-bold whitespace-nowrap">{t("fvPrice")} {money(price)}</span>
              <span className="w-0.5 h-11 bg-basira-cream mt-1" />
            </div>
          )}
          {typeof target === "number" && (
            <div className="absolute top-4 -translate-x-1/2 flex flex-col items-center" style={{ left: pos(target) }}>
              <span className="w-0.5 h-4 border-l-2 border-dashed border-basira-cream-dim" />
              <span className="text-[11px] text-basira-cream-dim whitespace-nowrap">{t("fvTarget")} {money(target)}</span>
            </div>
          )}
        </div>
        <div className="relative mt-1 text-xs text-basira-gold font-bold">
          <span className="absolute -translate-x-1/2" style={{ left: pos(low) }}>{money(low)}</span>
          {high !== low && <span className="absolute -translate-x-1/2" style={{ left: pos(high) }}>{money(high)}</span>}
        </div>
      </div>

      <div className="grid sm:grid-cols-3 gap-3">
        {valuation.methods.map((m) => (
          <div key={m.key} className="rounded-xl bg-basira-navy px-4 py-3">
            <p className="text-xs text-basira-cream-dim/80 mb-1">{t(`fvMethod_${m.key}`)}</p>
            {m.value !== null && m.value !== undefined ? (
              <p className="font-bold" dir="ltr">{money(m.value)}</p>
            ) : (
              <p className="text-xs text-basira-cream-dim">{t(`fvSkip_${m.skipped}`)}</p>
            )}
            <p className="text-[11px] text-basira-cream-dim/70 mt-1.5 leading-5">{t(`fvExplain_${m.key}`)}</p>
          </div>
        ))}
      </div>

      {typeof target === "number" && typeof targetGap === "number" && (
        <p className="text-sm text-basira-cream-dim leading-7 rounded-xl border border-basira-cream/10 p-4">
          {targetGap > 0 ? t("fvTargetAbove", { pct: pct(targetGap) }) : t("fvTargetBelow", { pct: pct(targetGap) })}
        </p>
      )}

      <div>
        <button onClick={() => setOpen((o) => !o)} className="text-sm font-bold text-basira-gold hover:underline">
          {open ? t("fvHideHow") : t("fvShowHow")}
        </button>
        {open && (
          <div className="mt-3 text-sm text-basira-cream-dim leading-7 space-y-2">
            <p>{t("fvHow1")}</p>
            {valuation.methods
              .filter((m) => m.key === "dcf" && m.value)
              .map((m) => (
                <p key="dcf" dir="auto">
                  {t("fvHowDcf", {
                    growth: (m.inputs.growth_rate * 100).toFixed(1),
                    terminal: (m.inputs.terminal_growth * 100).toFixed(1),
                    rate: (m.inputs.discount_rate * 100).toFixed(0),
                  })}
                </p>
              ))}
            <p>{t("fvHow2")}</p>
          </div>
        )}
      </div>
    </div>
  );
}
