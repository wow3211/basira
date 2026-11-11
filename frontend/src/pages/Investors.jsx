import { useState } from "react";
import { getInvestorLenses } from "../api/advisor";
import { LensPanel, School } from "../components/InvestorLenses";
import { useLang } from "../i18n/LanguageContext";

// Investor school (all users): how Graham, Buffett, Lynch and Templeton
// choose stocks, and a checker that counts how many of their published
// criteria a stored stock meets. Rule-based, no AI and no opinion.
export default function Investors() {
  const { t, lang } = useLang();
  const [ticker, setTicker] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  async function check(e) {
    e.preventDefault();
    if (!ticker.trim() || busy) return;
    setBusy(true); setError(""); setResult(null);
    try {
      setResult(await getInvestorLenses(ticker.trim()));
    } catch (err) {
      setError(err.response?.status === 404 ? t("invNotStored") : t("errUnexpected"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-6 py-10 space-y-8">
      <header className="space-y-3">
        <h1 className="text-3xl font-black">{t("invTitle")}</h1>
        <p className="text-sm leading-7 rounded-lg border border-basira-gold/30 bg-basira-gold/10 px-3 py-2 max-w-3xl">{t("invNotice")}</p>
      </header>

      <School t={t} lang={lang} />

      <section className="rounded-[24px] basira-glass shadow-basira p-6 space-y-4">
        <div>
          <h2 className="text-xl font-black">{t("invCheckTitle")}</h2>
          <p className="text-sm text-basira-cream-dim leading-7 mt-1">{t("invCheckHint")}</p>
        </div>
        <form onSubmit={check} className="flex flex-wrap items-end gap-3">
          <label className="flex-1 min-w-[200px]">
            <span className="block text-xs text-basira-cream-dim mb-1">{t("invTicker")}</span>
            <input id="inv-ticker" value={ticker} onChange={(e) => setTicker(e.target.value)} placeholder="AAPL / 2222.SR" dir="ltr"
              className="w-full rounded-xl bg-basira-navy border border-basira-cream/15 px-4 py-3 focus:outline-none focus:border-basira-cream/45" />
          </label>
          <button type="submit" disabled={busy} className="px-6 py-3 rounded-xl bg-basira-gold text-basira-ink font-black disabled:opacity-50">
            {t("invCheckBtn")}
          </button>
        </form>
        {error && <p className="text-sm text-red-300" role="alert">{error}</p>}
        {result && (
          <div className="space-y-3">
            <h3 className="text-lg font-black" dir="ltr">{result.ticker} <span className="text-sm text-basira-cream-dim font-normal">· {result.name}</span></h3>
            <LensPanel lenses={result} t={t} lang={lang} />
          </div>
        )}
      </section>
    </div>
  );
}
