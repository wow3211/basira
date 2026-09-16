import { motion } from "framer-motion";
import { useAuth } from "../context/AuthContext";

export default function Dashboard() {
  const { user } = useAuth();

  return (
    <div className="max-w-4xl mx-auto px-6 py-16">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
        <h1 className="text-3xl font-bold mb-2">أهلاً، {user?.full_name} 👋</h1>
        <p className="text-basira-cream-dim mb-10">هذي لوحتك الشخصية في بصيرة.</p>

        <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8">
          <h2 className="text-xl font-bold mb-3">البحث وتحليل الأسهم — قريباً</h2>
          <p className="text-basira-cream-dim leading-relaxed">
            هذي الشاشة رح تعرض البحث عن سهم أو صندوق مؤشر (ETF)، وبطاقة الأطروحة الاستثمارية (Investment Thesis
            Card) بمجرد ما تكتمل وحدات محرك النسب المالية ومصنّف الأخبار على الباك إند.
          </p>
        </div>
      </motion.div>
    </div>
  );
}
