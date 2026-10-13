import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import Logo from "../components/Logo";
import { useLang } from "../i18n/LanguageContext";

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  show: { opacity: 1, y: 0, transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] } },
};

const stagger = {
  hidden: {},
  show: { transition: { staggerChildren: 0.12, delayChildren: 0.2 } },
};

const FEATURES = [1, 2, 3];

export default function Landing() {
  const { t } = useLang();
  return (
    <div className="overflow-hidden">
      {/* Hero */}
      <section className="relative max-w-5xl mx-auto px-6 pt-24 pb-20 text-center">
        <motion.div initial="hidden" animate="show" variants={stagger} className="flex flex-col items-center gap-8">
          <motion.div variants={fadeUp}>
            <Logo size="xl" />
          </motion.div>

          <motion.p
            variants={fadeUp}
            className="text-sm md:text-base font-bold tracking-wide text-basira-cream/80 uppercase"
          >
            {t("landingSlogan")}
          </motion.p>

          <motion.h1 variants={fadeUp} className="text-4xl md:text-6xl font-black leading-tight max-w-3xl">
            {t("landingHeroA")} <span className="text-basira-cream">{t("landingHeroB")}</span>
          </motion.h1>

          <motion.p variants={fadeUp} className="text-lg md:text-xl text-basira-cream-dim max-w-2xl">
            {t("landingSub")}
          </motion.p>

          <motion.div variants={fadeUp} className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link
              to="/register"
              className="px-8 py-3.5 rounded-xl bg-basira-cream text-basira-navy font-bold text-lg hover:opacity-90 transition-opacity shadow-lg shadow-black/20"
            >
              {t("landingCtaStart")}
            </Link>
            <Link
              to="/login"
              className="px-8 py-3.5 rounded-xl border border-basira-cream/30 hover:bg-basira-cream/10 transition-colors text-lg"
            >
              {t("landingCtaLogin")}
            </Link>
          </motion.div>
        </motion.div>

        {/* soft ambient glow behind the hero, purely decorative */}
        <motion.div
          className="pointer-events-none absolute -top-32 left-1/2 -translate-x-1/2 w-[600px] h-[600px] rounded-full bg-basira-cream/10 blur-[120px]"
          animate={{ opacity: [0.4, 0.7, 0.4] }}
          transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
        />
      </section>

      {/* Problem framing */}
      <section className="max-w-4xl mx-auto px-6 py-14 text-center">
        <motion.p
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true, margin: "-80px" }}
          transition={{ duration: 0.8 }}
          className="text-basira-cream-dim text-lg leading-relaxed"
        >
          {t("landingProblem")}
        </motion.p>
      </section>

      {/* Features */}
      <section className="max-w-6xl mx-auto px-6 py-16 grid md:grid-cols-3 gap-6">
        {FEATURES.map((n, i) => (
          <motion.div
            key={n}
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.6, delay: i * 0.1 }}
            className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8 hover:border-basira-cream/30 transition-colors"
          >
            <h3 className="text-xl font-bold mb-3">{t(`landingFeature${n}Title`)}</h3>
            <p className="text-basira-cream-dim leading-relaxed">{t(`landingFeature${n}Body`)}</p>
          </motion.div>
        ))}
      </section>

      <footer className="text-center py-10 text-sm text-basira-cream-dim/70 border-t border-basira-cream/10">
        {t("landingFooter")}
      </footer>
    </div>
  );
}
