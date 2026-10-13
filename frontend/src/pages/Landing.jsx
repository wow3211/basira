import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import Logo from "../components/Logo";

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  show: { opacity: 1, y: 0, transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] } },
};

const stagger = {
  hidden: {},
  show: { transition: { staggerChildren: 0.12, delayChildren: 0.2 } },
};

const FEATURES = [
  {
    title: "بيانات كلها بمكان وحد",
    body: "الأسعار، القوائم المالية، والأخبار — كل شي بلوحة وحدة، بدل ما تفتح خمس مواقع عشان تفهم سهم واحد.",
  },
  {
    title: "تفسير يفهمه أي واحد، مو بس رقم",
    body: "بطاقة الأطروحة الاستثمارية توريك ليه السهم يبان قوي أو فيه خطر، ومربوطة مباشرة بالدليل اللي بنينا عليه القرار.",
  },
  {
    title: "مبني للي يبي يتعلم",
    body: "تصنيفات مخاطر بسيطة (منخفض / متوسط / مرتفع) بدل مصطلحات مالية صعبة تحتاج تكون متخصص عشانها.",
  },
];

export default function Landing() {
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
            بصيرة — عين تشوف اللي وراء الرقم
          </motion.p>

          <motion.h1 variants={fadeUp} className="text-4xl md:text-6xl font-black leading-tight max-w-3xl">
            قرر وأنت فاهم، <span className="text-basira-cream">مو بس شايف رقم يطلع وينزل</span>
          </motion.h1>

          <motion.p variants={fadeUp} className="text-lg md:text-xl text-basira-cream-dim max-w-2xl">
            بصيرة منصة ذكاء اصطناعي يشرح لك قراراته (XAI)، تجمع لك أسعار الأسهم والقوائم المالية والأخبار بمكان
            وحد، وتوضح ليه السهم يبان قوي أو فيه خطورة — بشرح واضح مو تعقيد. سواء أول مرة تستثمر أو طالب تتعلم،
            بصيرة تمشي معك خطوة خطوة.
          </motion.p>

          <motion.div variants={fadeUp} className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link
              to="/register"
              className="px-8 py-3.5 rounded-xl bg-basira-cream text-basira-navy font-bold text-lg hover:opacity-90 transition-opacity shadow-lg shadow-black/20"
            >
              ابدأ مجاناً
            </Link>
            <Link
              to="/login"
              className="px-8 py-3.5 rounded-xl border border-basira-cream/30 hover:bg-basira-cream/10 transition-colors text-lg"
            >
              عندي حساب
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
          أغلب مواقع التحليل المالي تقولك "بيع" أو "اشترِ" وخلاص — بدون ما تفهم ليه. بصيرة غير كذا: كل توصية
          مربوطة بالدليل اللي وراها، نسبة مالية معينة تغيرت أو خبر أثّر على السعر — تشوف السبب مو بس النتيجة.
        </motion.p>
      </section>

      {/* Features */}
      <section className="max-w-6xl mx-auto px-6 py-16 grid md:grid-cols-3 gap-6">
        {FEATURES.map((f, i) => (
          <motion.div
            key={f.title}
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.6, delay: i * 0.1 }}
            className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8 hover:border-basira-cream/30 transition-colors"
          >
            <h3 className="text-xl font-bold mb-3">{f.title}</h3>
            <p className="text-basira-cream-dim leading-relaxed">{f.body}</p>
          </motion.div>
        ))}
      </section>

      <footer className="text-center py-10 text-sm text-basira-cream-dim/70 border-t border-basira-cream/10">
        بصيرة — مشروع تخرج، قسم نظم المعلومات، جامعة الإمام محمد بن سعود الإسلامية
      </footer>
    </div>
  );
}
