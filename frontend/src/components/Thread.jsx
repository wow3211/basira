import { useLang } from "../i18n/LanguageContext";
import { INVESTORS } from "../data/investorStyles";

// Building blocks for "thread"-style reports (short punchy lines, a bold
// label per point, numbered source chips) - shared by the stock report and
// the world-news brief.

export function Sources({ ids, sources }) {
  const { t, lang } = useLang();
  if (!ids?.length) return null;
  return (
    <span className="inline-flex flex-wrap gap-1 ms-1 align-middle">
      {ids.map((id) => {
        const src = sources?.[id];
        if ((id.startsWith("N") || id.startsWith("W")) && src?.url) {
          const world = id.startsWith("W");
          return (
            <a key={id} href={src.url} target="_blank" rel="noopener noreferrer" title={`${src.headline} — ${src.source}, ${src.date}`}
              className={`text-[10px] leading-4 px-1.5 rounded font-bold ${world ? "bg-sky-400/15 text-sky-300 hover:bg-sky-400/30" : "bg-basira-gold/15 text-basira-gold hover:bg-basira-gold/30"}`}>
              {world ? "🌐" : ""}{id.slice(1)}
            </a>
          );
        }
        if (src?.type === "lens") {  // an investor-method lens in the experimental advisor
          const inv = INVESTORS.find((x) => x.key === src.lens);
          return <span key={id} className="text-[10px] leading-4 px-1.5 rounded font-bold bg-violet-400/15 text-violet-300">{inv ? inv.name[lang] : id}</span>;
        }
        if (src?.type === "sec") {  // a company or the group total in a sector study
          const cls = "text-[10px] leading-4 px-1.5 rounded font-bold bg-emerald-400/15 text-emerald-300";
          return src.url ? (
            <a key={id} href={src.url} target="_blank" rel="noopener noreferrer" title={src.title} className={`${cls} hover:bg-emerald-400/30`} dir="ltr">{src.label}</a>
          ) : (
            <span key={id} title={src.title} className={cls} dir="ltr">{src.label}</span>
          );
        }
        const label = { F: t("aiSrcF"), V: t("aiSrcV"), P: t("aiSrcP"), H: t("aiSrcH") }[id];
        return label ? (
          <span key={id} className="text-[10px] leading-4 px-1.5 rounded bg-basira-cream/10 text-basira-cream-dim">{label}</span>
        ) : null;
      })}
    </span>
  );
}

export function ThreadSection({ title, points, sources, accent = "bg-basira-gold" }) {
  if (!points?.length) return null;
  return (
    <section className="space-y-2">
      <h3 className="flex items-center gap-2 font-black text-[15px]">
        <span className={`w-1 h-4 rounded-full ${accent}`} />
        {title}
      </h3>
      <ul className="space-y-2 ps-3">
        {points.map((p, i) => (
          <li key={i} className="text-sm leading-7 text-basira-cream/90">
            <span className="text-basira-cream-dim me-1">-</span>
            {p.title && <b className="text-basira-cream">{p.title}: </b>}
            {p.text}
            <Sources ids={p.sources} sources={sources} />
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Takeaway({ label, text }) {
  if (!text) return null;
  return (
    <div className="rounded-xl bg-basira-gold/10 border border-basira-gold/30 px-4 py-3">
      <p className="text-sm leading-7"><b className="text-basira-gold">{label}: </b>{text}</p>
    </div>
  );
}
