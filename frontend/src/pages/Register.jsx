import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import Logo from "../components/Logo";
import { useLang } from "../i18n/LanguageContext";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const { t } = useLang();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(fullName, email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(
        err.response?.data?.detail === "User already exists"
          ? t("errEmailTaken")
          : t("errUnexpected")
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-[80vh] flex items-center justify-center px-6">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="w-full max-w-md"
      >
        <div className="flex justify-center mb-8">
          <Logo size="md" animated={false} />
        </div>

        <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-8">
          <h1 className="text-2xl font-bold text-center mb-6">{t("registerTitle")}</h1>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm text-basira-cream-dim mb-1.5">{t("fullName")}</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-4 py-2.5 focus:outline-none focus:border-basira-cream/60 transition-colors"
              />
            </div>
            <div>
              <label className="block text-sm text-basira-cream-dim mb-1.5">{t("email")}</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-4 py-2.5 focus:outline-none focus:border-basira-cream/60 transition-colors"
                dir="ltr"
              />
            </div>
            <div>
              <label className="block text-sm text-basira-cream-dim mb-1.5">{t("password")}</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-4 py-2.5 focus:outline-none focus:border-basira-cream/60 transition-colors"
                dir="ltr"
              />
            </div>

            {error && <p className="text-red-300 text-sm text-center">{error}</p>}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-basira-cream text-basira-navy font-bold py-2.5 hover:opacity-90 transition-opacity disabled:opacity-50"
            >
              {submitting ? t("registerSubmitting") : t("registerSubmit")}
            </button>
          </form>

          <p className="text-center text-sm text-basira-cream-dim mt-6">
            {t("haveAccount")}{" "}
            <Link to="/login" className="text-basira-cream font-semibold hover:underline">
              {t("loginNow")}
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}
