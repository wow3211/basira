import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { useLang } from "../i18n/LanguageContext";
import { addUser, configureDataSource, deleteUser, listDataSources, listUsers } from "../api/admin";
import SearchInsights from "../components/SearchInsights";

const TABS = [
  { key: "users", labelKey: "tabUsers" },
  { key: "keys", labelKey: "tabKeys" },
  { key: "insights", labelKey: "tabInsights" },
];

export default function Admin() {
  const { t } = useLang();
  const [tab, setTab] = useState("users");

  return (
    <div className="max-w-5xl mx-auto px-6 py-16">
      <h1 className="text-3xl font-bold mb-2">{t("adminTitle")}</h1>
      <p className="text-basira-cream-dim mb-8">{t("adminSub")}</p>

      <div className="flex gap-2 mb-8 border-b border-basira-cream/10">
        {TABS.map((tb) => (
          <button
            key={tb.key}
            onClick={() => setTab(tb.key)}
            className={`px-5 py-3 font-semibold border-b-2 transition-colors ${
              tab === tb.key
                ? "border-basira-cream text-basira-cream"
                : "border-transparent text-basira-cream-dim hover:text-basira-cream"
            }`}
          >
            {t(tb.labelKey)}
          </button>
        ))}
      </div>

      {tab === "users" && <UsersPanel />}
      {tab === "keys" && <DataSourcesPanel />}
      {tab === "insights" && <SearchInsights />}
    </div>
  );
}

function Card({ children }) {
  return <div className="rounded-2xl border border-basira-cream/10 bg-basira-navy-light p-6">{children}</div>;
}

function ErrorText({ children }) {
  if (!children) return null;
  return <p className="text-red-300 text-sm mt-2">{children}</p>;
}

// ---------- Users (UC07 add / UC08 delete / UC09 view all) ----------

function UsersPanel() {
  const { t } = useLang();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ fullName: "", email: "", role: "user", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      setUsers(await listUsers());
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleAdd(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await addUser(form);
      setForm({ fullName: "", email: "", role: "user", password: "" });
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || t("errAddUser"));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id) {
    if (!confirm(t("confirmDeleteUser"))) return;
    await deleteUser(id);
    await refresh();
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid md:grid-cols-2 gap-6">
      <Card>
        <h2 className="font-bold text-lg mb-4">{t("addUser")}</h2>
        <form onSubmit={handleAdd} className="space-y-3">
          <input
            required
            placeholder={t("phFullName")}
            value={form.fullName}
            onChange={(e) => setForm({ ...form, fullName: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <input
            required
            type="email"
            placeholder={t("phEmail")}
            dir="ltr"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <input
            required
            type="password"
            minLength={8}
            placeholder={t("phTempPassword")}
            dir="ltr"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <select
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2"
          >
            <option value="user">{t("roleUser")}</option>
            <option value="admin">{t("roleAdmin")}</option>
          </select>
          <button
            disabled={submitting}
            className="w-full rounded-lg bg-basira-cream text-basira-navy font-bold py-2 hover:opacity-90 transition-opacity disabled:opacity-50"
          >
            {submitting ? t("adding") : t("add")}
          </button>
          <ErrorText>{error}</ErrorText>
        </form>
      </Card>

      <Card>
        <h2 className="font-bold text-lg mb-4">{t("allUsers")}</h2>
        {loading ? (
          <p className="text-basira-cream-dim">{t("loadingDots")}</p>
        ) : (
          <ul className="space-y-2 max-h-96 overflow-y-auto">
            {users.map((u) => (
              <li
                key={u.id}
                className="flex items-center justify-between rounded-lg bg-basira-navy px-3 py-2.5 text-sm"
              >
                <div>
                  <p className="font-semibold">{u.full_name}</p>
                  <p className="text-basira-cream-dim" dir="ltr">
                    {u.email} · {u.role}
                  </p>
                </div>
                <button
                  onClick={() => handleDelete(u.id)}
                  className="text-red-300 hover:text-red-200 px-2 py-1 text-xs"
                >
                  {t("delete")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </motion.div>
  );
}

// ---------- Data sources / API keys (UC10) ----------

function DataSourcesPanel() {
  const { t } = useLang();
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ providerName: "", apiKey: "", endpointUrl: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      setSources(await listDataSources());
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleAdd(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await configureDataSource(form);
      setForm({ providerName: "", apiKey: "", endpointUrl: "" });
      await refresh();
    } catch (err) {
      setError(err.response?.data?.detail || t("errSaveSource"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid md:grid-cols-2 gap-6">
      <Card>
        <h2 className="font-bold text-lg mb-4">{t("addKey")}</h2>
        <form onSubmit={handleAdd} className="space-y-3">
          <input
            required
            placeholder={t("phProvider")}
            value={form.providerName}
            onChange={(e) => setForm({ ...form, providerName: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <input
            required
            placeholder="API Key"
            dir="ltr"
            value={form.apiKey}
            onChange={(e) => setForm({ ...form, apiKey: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <input
            required
            placeholder={t("phEndpoint")}
            dir="ltr"
            value={form.endpointUrl}
            onChange={(e) => setForm({ ...form, endpointUrl: e.target.value })}
            className="w-full rounded-lg bg-basira-navy border border-basira-cream/20 px-3 py-2 focus:outline-none focus:border-basira-cream/60"
          />
          <button
            disabled={submitting}
            className="w-full rounded-lg bg-basira-cream text-basira-navy font-bold py-2 hover:opacity-90 transition-opacity disabled:opacity-50"
          >
            {submitting ? t("saving") : t("save")}
          </button>
          <ErrorText>{error}</ErrorText>
        </form>
      </Card>

      <Card>
        <h2 className="font-bold text-lg mb-4">{t("activeSources")}</h2>
        {loading ? (
          <p className="text-basira-cream-dim">{t("loadingDots")}</p>
        ) : sources.length === 0 ? (
          <p className="text-basira-cream-dim">{t("noSources")}</p>
        ) : (
          <ul className="space-y-2">
            {sources.map((s) => (
              <li key={s.id} className="rounded-lg bg-basira-navy px-3 py-2.5 text-sm">
                <div className="flex items-center justify-between">
                  <p className="font-semibold">{s.provider_name}</p>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full ${
                      s.status === "active" ? "bg-green-500/20 text-green-300" : "bg-basira-cream/10"
                    }`}
                  >
                    {s.status}
                  </span>
                </div>
                <p className="text-basira-cream-dim text-xs mt-1" dir="ltr">
                  {s.endpoint_url}
                </p>
                {/* API key itself is never returned by the backend - shown as
                    dots on purpose, this isn't a bug. */}
                <p className="text-basira-cream-dim text-xs mt-1" dir="ltr">
                  key: ••••••••
                </p>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </motion.div>
  );
}
