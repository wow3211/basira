import { createContext, useContext, useEffect, useState } from "react";
import { fetchCurrentUser, loginUser, registerUser } from "../api/auth";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // "loading" covers the brief moment on page load where we have a saved
  // token and are asking the backend "who does this belong to?" - without
  // this, a logged-in user briefly flashes as logged-out on every refresh.
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("basira_token");
    if (!token) {
      setLoading(false);
      return;
    }
    fetchCurrentUser()
      .then(setUser)
      .catch(() => localStorage.removeItem("basira_token"))
      .finally(() => setLoading(false));
  }, []);

  // The session expired (or the token is no longer valid): sign out locally.
  useEffect(() => {
    const onUnauthorized = () => setUser(null);
    window.addEventListener("basira:unauthorized", onUnauthorized);
    return () => window.removeEventListener("basira:unauthorized", onUnauthorized);
  }, []);

  async function login(email, password) {
    const { access_token } = await loginUser({ email, password });
    localStorage.setItem("basira_token", access_token);
    const me = await fetchCurrentUser();
    setUser(me);
    return me;
  }

  async function register(fullName, email, password) {
    await registerUser({ fullName, email, password });
    // Registering doesn't log you in automatically on the backend (UC07's
    // sibling, public self-registration, just creates the account) - so we
    // chain a login right after for a smoother one-step signup experience.
    return login(email, password);
  }

  function logout() {
    localStorage.removeItem("basira_token");
    setUser(null);
  }

  const value = { user, loading, isAdmin: user?.role === "admin", login, register, logout };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
