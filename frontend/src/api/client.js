import axios from "axios";

// One shared axios instance for the whole app, instead of every component
// building its own request from scratch. baseURL comes from .env so the
// same code works against localhost, Docker, or a deployed backend without
// editing a single file - just change VITE_API_BASE_URL.
export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
});

// Attach the saved JWT (if any) to every outgoing request automatically, so
// components never have to remember to do this themselves.
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("basira_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// If the backend ever says "your token is invalid/expired" (401), log the
// user out locally instead of leaving the app in a broken half-logged-in
// state.
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLogin = error.config?.url?.includes("/api/auth/login");
    if (error.response?.status === 401 && !isLogin) {
      localStorage.removeItem("basira_token");
      // AuthContext listens for this and clears the user, which sends every
      // protected page back to the login screen.
      window.dispatchEvent(new Event("basira:unauthorized"));
    }
    return Promise.reject(error);
  }
);
