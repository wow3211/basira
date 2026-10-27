import { useLang } from "../i18n/LanguageContext";

export function timeAgo(iso, lang) {
  const hours = Math.max(0, Math.round((Date.now() - Date.parse(`${iso}Z`)) / 36e5));
  if (lang === "en") return hours < 1 ? "just now" : hours < 24 ? `${hours}h ago` : `${Math.round(hours / 24)}d ago`;
  return hours < 1 ? "الآن" : hours < 24 ? `قبل ${hours} ساعة` : `قبل ${Math.round(hours / 24)} يوم`;
}

// A plain, scannable list of headlines: headline (link), source, how long ago.
export default function NewsList({ items, emptyText }) {
  const { lang } = useLang();
  if (!items?.length) return <p className="text-sm text-basira-cream-dim py-2">{emptyText}</p>;
  return (
    <ul className="divide-y divide-basira-cream/10">
      {items.map((n) => (
        <li key={n.url} className="py-2.5">
          <a href={n.url} target="_blank" rel="noopener noreferrer" dir="auto" className="block text-sm font-bold leading-6 hover:text-basira-gold">
            {n.headline}
          </a>
          <p className="text-xs text-basira-cream-dim mt-0.5" dir="auto">
            {n.source} · {timeAgo(n.publish_date, lang)}
          </p>
        </li>
      ))}
    </ul>
  );
}
