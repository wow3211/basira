import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { askAssistant } from "../api/chat";
import { useLang } from "../i18n/LanguageContext";

// Floating "Ask Basira" assistant, available on every page after sign-in.
// The conversation lives only in this browser tab (nothing is stored on the
// server). Every answer shows the Basira data it used as source chips.
const SUGGESTIONS = ["chatSuggest1", "chatSuggest2", "chatSuggest3"];

function SourceChip({ src, t }) {
  const label = src.headline
    ? src.headline
    : <><bdi>{src.ticker}</bdi> · {t(`chatSrc_${src.item?.[0] || "P"}`)}{src.period ? <> <bdi>{src.period}</bdi></> : null}</>;
  const title = src.headline || `${src.ticker} ${src.period || ""}`;
  const cls = "inline-block max-w-full truncate text-[11px] leading-5 px-2 rounded-md bg-basira-gold/15 text-basira-gold hover:bg-basira-gold/30";
  if (src.url) {
    return <a href={src.url} target="_blank" rel="noopener noreferrer" className={cls} title={title}>{label}</a>;
  }
  return <Link to={src.page || "#"} className={cls} title={title}>{label}</Link>;
}

export default function ChatAssistant() {
  const { t, lang } = useLang();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]); // {role, content, sources?, grounded?, error?}
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const listRef = useRef(null);
  const inputRef = useRef(null);

  const ticker = location.pathname === "/dashboard" ? new URLSearchParams(location.search).get("ticker") : null;

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  async function send(text) {
    const question = (text ?? input).trim();
    if (!question || busy) return;
    const history = messages.filter((m) => !m.error).map(({ role, content }) => ({ role, content }));
    setMessages((m) => [...m, { role: "user", content: question }]);
    setInput("");
    setBusy(true);
    try {
      const body = await askAssistant(question, history, lang, ticker);
      if (body.available === false) {
        setMessages((m) => [...m, { role: "assistant", content: t("chatNoAi"), error: true }]);
      } else {
        setMessages((m) => [...m, { role: "assistant", content: body.answer, sources: body.sources, grounded: body.grounded }]);
      }
    } catch (err) {
      const status = err.response?.status;
      const msg = status === 429 ? t("chatLimit") : t("chatError");
      setMessages((m) => [...m, { role: "assistant", content: msg, error: true }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="print:hidden fixed bottom-5 end-5 z-40 flex items-center gap-2 ps-4 pe-5 h-12 rounded-full bg-basira-gold text-basira-ink font-black shadow-basira hover:brightness-110"
          aria-label={t("chatOpen")}
        >
          <svg viewBox="0 0 24 24" className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z" />
          </svg>
          {t("chatOpen")}
        </button>
      )}

      {open && (
        <section
          role="dialog"
          aria-label={t("chatTitle")}
          className="print:hidden fixed z-40 bottom-0 end-0 sm:bottom-5 sm:end-5 w-full sm:w-[400px] h-[85vh] sm:h-[600px] flex flex-col rounded-t-2xl sm:rounded-2xl border border-basira-cream/15 bg-basira-navy-light shadow-basira"
        >
          <header className="flex items-start justify-between gap-3 px-5 py-4 border-b border-basira-cream/10">
            <div>
              <h2 className="font-black text-lg">{t("chatTitle")}</h2>
              <p className="text-[11px] text-basira-cream-dim leading-5">{t("chatSubtitle")}</p>
            </div>
            <div className="flex gap-1">
              {messages.length > 0 && (
                <button type="button" onClick={() => setMessages([])} className="text-xs px-2 h-8 rounded-lg text-basira-cream-dim hover:bg-basira-cream/10">
                  {t("chatNew")}
                </button>
              )}
              <button type="button" onClick={() => setOpen(false)} aria-label={t("chatClose")} className="w-8 h-8 rounded-lg grid place-items-center text-basira-cream-dim hover:bg-basira-cream/10">
                <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M6 6l12 12M18 6 6 18" /></svg>
              </button>
            </div>
          </header>

          <div ref={listRef} className="flex-1 overflow-y-auto px-4 py-4 space-y-3" aria-live="polite">
            {messages.length === 0 && (
              <div className="space-y-3">
                <p className="text-sm text-basira-cream-dim leading-7">{t("chatWelcome")}</p>
                <div className="flex flex-col gap-2">
                  {[...(ticker ? ["chatSuggestTicker"] : []), ...SUGGESTIONS].map((k) => (
                    <button key={k} type="button" onClick={() => send(t(k, { ticker }))}
                      className="text-start text-sm px-3 py-2 rounded-xl border border-basira-cream/15 hover:bg-basira-cream/10">
                      {t(k, { ticker })}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m, i) => (
              <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
                <div className={`max-w-[88%] rounded-2xl px-4 py-2.5 text-sm leading-7 whitespace-pre-line ${
                  m.role === "user" ? "bg-basira-gold/20 text-basira-cream" : m.error ? "bg-red-400/10 text-red-200" : "bg-basira-navy"}`}>
                  {m.content}
                  {m.role === "assistant" && !m.error && (
                    <div className="mt-2 space-y-1">
                      {m.sources?.length > 0 && (
                        <div className="flex flex-wrap gap-1">
                          <span className="text-[11px] text-basira-cream-dim">{t("chatSources")}</span>
                          {m.sources.map((s) => <SourceChip key={s.id} src={s} t={t} />)}
                        </div>
                      )}
                      {!m.grounded && <p className="text-[11px] text-basira-cream-dim">{t("chatGeneral")}</p>}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {busy && (
              <div className="flex justify-start">
                <div className="rounded-2xl px-4 py-3 bg-basira-navy text-sm text-basira-cream-dim">{t("chatThinking")}</div>
              </div>
            )}
          </div>

          <form onSubmit={(e) => { e.preventDefault(); send(); }} className="border-t border-basira-cream/10 p-3 space-y-2">
            <div className="flex gap-2">
              <label htmlFor="chat-input" className="sr-only">{t("chatPlaceholder")}</label>
              <input id="chat-input" ref={inputRef} value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000}
                placeholder={t("chatPlaceholder")}
                className="flex-1 min-w-0 rounded-xl bg-basira-navy border border-basira-cream/15 px-3 py-2.5 text-sm focus:outline-none focus:border-basira-cream/45" />
              <button type="submit" disabled={busy || !input.trim()} className="px-4 rounded-xl bg-basira-gold text-basira-ink font-black text-sm disabled:opacity-50">
                {t("chatSend")}
              </button>
            </div>
            <p className="text-[10px] text-basira-cream-dim/80 leading-4">{t("chatDisclaimer")}</p>
          </form>
        </section>
      )}
    </>
  );
}
