import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { useLang } from "../i18n/LanguageContext";
import { getWatchlist } from "../api/watchlist";
import { formatMoney } from "../utils/money";

const fadeUp = { hidden: { opacity: 0, y: 22 }, show: { opacity: 1, y: 0, transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] } } };
const stagger = { hidden: {}, show: { transition: { staggerChildren: 0.1, delayChildren: 0.15 } } };

// Quick picks: one click opens the analysis for a well-known stock.
const QUICK = [
  { ticker: "2222.SR", name: "Saudi Aramco" },
  { ticker: "AAPL", name: "Apple Inc." },
  { ticker: "1120.SR", name: "Al Rajhi Bank" },
  { ticker: "NVDA", name: "NVIDIA" },
];

// Signed-in home page. Everything with numbers here is either the user's own
// data (their watchlist) or clearly labelled as an illustrative example.
export default function Home() {
  const { t } = useLang();
  const [watch, setWatch] = useState(null);

  useEffect(() => {
    getWatchlist().then(setWatch).catch(() => setWatch([]));
  }, []);

  return (
    <div className="relative overflow-hidden">
      <div className="absolute inset-0 basira-grid pointer-events-none" />
      <div className="absolute -top-32 start-1/3 w-[28rem] h-[28rem] rounded-full bg-basira-gold/10 blur-[120px] pointer-events-none" />

      <section className="relative max-w-5xl mx-auto px-6 pt-14 lg:pt-20 pb-12 text-center">
        <motion.div initial="hidden" animate="show" variants={stagger}>
          <motion.div variants={fadeUp} className="inline-flex items-center gap-2 px-4 py-2 rounded-full border border-basira-cream/15 bg-basira-cream/5 text-xs sm:text-sm font-bold tracking-wide mb-8">
            <span className="w-2 h-2 rounded-full bg-basira-gold animate-pulse" />
            {t("homeEyebrow")}
          </motion.div>

          <motion.h1 variants={fadeUp} dir="ltr" className="font-display text-5xl sm:text-6xl lg:text-7xl font-bold leading-[1.05] tracking-tight">
            The Truth Behind the <span className="italic text-basira-gold">Stock Market.</span>
          </motion.h1>

          <motion.p variants={fadeUp} className="mt-6 text-lg sm:text-xl font-bold text-basira-cream/90">
            {t("homeSubtitle")}
          </motion.p>
          <motion.p variants={fadeUp} className="mt-4 text-base sm:text-lg text-basira-cream-dim leading-8 max-w-2xl mx-auto">
            {t("homeDesc")}
          </motion.p>

          <motion.div variants={fadeUp} className="flex flex-wrap justify-center gap-3 mt-9">
            <Link to="/dashboard" className="px-7 py-3.5 rounded-xl bg-basira-gold text-basira-ink font-black shadow-basira hover:-translate-y-1">
              {t("homeCtaStart")}
            </Link>
            <a href="#sample" className="px-7 py-3.5 rounded-xl border border-basira-cream/20 bg-basira-cream/5 font-bold hover:bg-basira-cream/10 hover:-translate-y-1">
              {t("homeCtaSample")}
            </a>
          </motion.div>

          <motion.div variants={fadeUp} className="mt-9 flex flex-wrap items-center justify-center gap-2 text-sm">
            <span className="text-basira-cream-dim me-1">{t("homeTry")}</span>
            {QUICK.map((q) => (
              <Link
                key={q.ticker}
                to={`/dashboard?ticker=${encodeURIComponent(q.ticker)}`}
                className="px-3 py-1.5 rounded-full bg-basira-cream/5 border border-basira-cream/10 hover:border-basira-gold/50 hover:text-basira-gold"
                dir="ltr"
              >
                <span className="font-bold">{q.ticker}</span> <span className="text-basira-cream-dim">· {q.name}</span>
              </Link>
            ))}
          </motion.div>
        </motion.div>
      </section>

      <section className="relative max-w-5xl mx-auto px-6 pb-16 grid lg:grid-cols-5 gap-6">
        {/* Illustrative thesis card - fictional company, labelled as an example. */}
        <motion.div
          id="sample"
          initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.6 }}
          className="lg:col-span-3 rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 scroll-mt-24"
        >
          <div className="flex items-start justify-between gap-3 flex-wrap mb-5">
            <div>
              <p className="text-xs uppercase tracking-[.18em] text-basira-gold font-bold">{t("homeSampleTag")}</p>
              <h2 className="text-xl font-black mt-1">{t("homeSampleTitle")}</h2>
            </div>
            <span className="text-xs px-3 py-1.5 rounded-full border font-bold bg-green-500/15 text-green-300 border-green-400/30">{t("riskLow")}</span>
          </div>
          <p className="rounded-xl bg-basira-navy/70 p-4 leading-7 text-basira-cream/90 mb-5">{t("homeSampleSummary")}</p>
          <div className="grid sm:grid-cols-2 gap-4 text-sm">
            <div>
              <p className="font-bold text-green-300 mb-2">{t("strengths")}</p>
              <ul className="space-y-2 text-basira-cream-dim leading-6">
                <li>{t("homeSampleS1")}</li>
                <li>{t("homeSampleS2")}</li>
              </ul>
            </div>
            <div>
              <p className="font-bold text-red-300 mb-2">{t("risks")}</p>
              <ul className="space-y-2 text-basira-cream-dim leading-6">
                <li>{t("homeSampleR1")}</li>
              </ul>
            </div>
          </div>
          <p className="text-xs text-basira-cream-dim/70 mt-5">{t("homeSampleNote")}</p>
        </motion.div>

        {/* The user's own watchlist, kept short and simple. */}
        <motion.div
          initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.6, delay: 0.08 }}
          className="lg:col-span-2 rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 flex flex-col"
        >
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-black">{t("navWatchlist")}</h2>
            <Link to="/watchlist" className="text-sm text-basira-gold font-bold hover:underline">{t("homeSeeAll")}</Link>
          </div>
          {watch === null && <p className="text-basira-cream-dim text-sm">{t("wlLoading")}</p>}
          {watch && watch.length === 0 && (
            <p className="text-basira-cream-dim text-sm leading-7">{t("homeWatchEmpty")}</p>
          )}
          {watch && watch.length > 0 && (
            <ul className="divide-y divide-basira-cream/10 -mx-2">
              {watch.slice(0, 5).map((item) => (
                <li key={item.ticker}>
                  <Link to={`/dashboard?ticker=${encodeURIComponent(item.ticker)}`} className="flex items-center justify-between gap-3 px-2 py-3 rounded-lg hover:bg-basira-cream/5">
                    <span className="min-w-0" dir="ltr">
                      <span className="block font-bold truncate">{item.asset_name || item.ticker}</span>
                      <span className="block text-xs text-basira-cream-dim">{item.ticker}</span>
                    </span>
                    <span className="font-bold shrink-0" dir="ltr">
                      {item.latest_close !== null ? formatMoney(item.latest_close, item.currency) : "—"}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </motion.div>
      </section>

      <p className="relative text-center text-xs text-basira-cream-dim/70 pb-10 px-6">{t("homeDisclaimer")}</p>
    </div>
  );
}
