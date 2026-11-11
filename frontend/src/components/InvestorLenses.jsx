import { CHECKS, FIT, INVESTORS, LYNCH_CATEGORY } from "../data/investorStyles";

// How the published methods of four well-known investors look at one stock
// (LensPanel), and a short lesson on each method (School). Both are
// educational and rule-based: a lens counts how many published criteria the
// stock's data meets; it is not an opinion on the stock.
export function LensPanel({ lenses, views, sources, t, lang }) {
  if (!lenses) return null;
  return (
    <section className="space-y-3">
      <h3 className="flex items-center gap-2 font-black text-[15px]"><span className="w-1 h-4 rounded-full bg-violet-400" />{t("advLenses")}</h3>
      <div className="grid md:grid-cols-2 gap-3">
        {INVESTORS.map((inv) => {
          const lens = lenses[inv.key];
          if (!lens) return null;
          const fit = FIT[lens.fit] || FIT.insufficient;
          const view = views?.find((v) => v.lens === inv.key);
          return (
            <div key={inv.key} className="rounded-xl bg-basira-cream/5 border border-basira-cream/10 p-4 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <b>{inv.name[lang]}</b>
                <span className={`text-[11px] px-2 py-0.5 rounded-full font-bold ${fit.cls}`}>{fit[lang]}</span>
                <span className="text-[11px] text-basira-cream-dim">{t("advLensMet", { met: lens.met, checked: lens.checked })}</span>
              </div>
              <ul className="space-y-1 text-xs">
                {lens.checks.map((c) => (
                  <li key={c.key} className="flex items-start gap-2">
                    <span className={c.ok === true ? "text-emerald-300" : c.ok === false ? "text-red-300" : "text-basira-cream-dim"}>
                      {c.ok === true ? "✓" : c.ok === false ? "✗" : "–"}
                    </span>
                    <span className="flex-1">{CHECKS[c.key]?.[lang] || c.key}</span>
                    <span className="text-basira-cream-dim" dir="ltr">{c.value ?? t("advNoData")}</span>
                  </li>
                ))}
              </ul>
              {inv.key === "lynch" && lens.category && (
                <p className="text-xs">{t("advLynchCat")}: <b>{LYNCH_CATEGORY[lens.category]?.[lang]}</b></p>
              )}
              {view && <p className="text-sm leading-6 text-basira-cream/90 border-t border-basira-cream/10 pt-2">{view.view}</p>}
            </div>
          );
        })}
      </div>
      <p className="text-[11px] text-basira-cream-dim">{t("advLensNote")}</p>
    </section>
  );
}

export function School({ t, lang }) {
  return (
    <div className="space-y-4">
      <p className="text-basira-cream-dim leading-7 max-w-3xl">{t("advLearnIntro")}</p>
      <div className="grid md:grid-cols-2 gap-4">
        {INVESTORS.map((inv) => (
          <article key={inv.key} className="rounded-[24px] basira-glass shadow-basira p-6 space-y-3">
            <header>
              <h3 className="text-xl font-black">{inv.name[lang]}</h3>
              <p className="text-sm text-basira-gold font-bold">{inv.tag[lang]}</p>
            </header>
            <div><h4 className="text-sm font-black text-emerald-300">{t("advWhen")}</h4><p className="text-sm leading-7">{inv.when[lang]}</p></div>
            <div>
              <h4 className="text-sm font-black text-sky-300">{t("advHow")}</h4>
              <ul className="text-sm leading-7 space-y-0.5">{inv.how[lang].map((x, i) => <li key={i}>- {x}</li>)}</ul>
            </div>
            <div><h4 className="text-sm font-black text-violet-300">{t("advWhy")}</h4><p className="text-sm leading-7">{inv.why[lang]}</p></div>
            {inv.quote && (
              <blockquote className="text-sm italic border-s-2 border-basira-gold/50 ps-3 text-basira-cream/80" dir="ltr">
                “{inv.quote.text}” <span className="not-italic text-xs text-basira-cream-dim">— {inv.quote.by}</span>
              </blockquote>
            )}
            <ul className="text-[11px] text-basira-cream-dim space-y-0.5">
              {inv.sources.map((src, i) => (
                <li key={i}><a href={src.url} target="_blank" rel="noopener noreferrer" className="underline hover:text-basira-gold" dir="ltr">{src.label}</a></li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </div>
  );
}
