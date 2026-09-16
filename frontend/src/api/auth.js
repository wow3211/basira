import { apiClient } from "./client";

export async function registerUser({ fullName, email, password }) {
  const { data } = await apiClient.post("/api/auth/register", {
    full_name: fullName,
    email,
    password,
  });
  return data;
}

export async function loginUser({ email, password }) {
  // The backend's /api/auth/login is an OAuth2 "password flow" endpoint
  // (FastAPI's standard for this), which means it expects
  // application/x-www-form-urlencoded fields named "username"/"password" -
  // not JSON, even though we're logging in with an email. Wrapping that
  // quirk here means every screen that logs in just calls loginUser({email,
  // password}) and never has to know about form-encoding.
  const form = new URLSearchParams();
  form.append("username", email);
  form.append("password", password);

  const { data } = await apiClient.post("/api/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  return data; // { access_token, token_type }
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get("/api/auth/me");
  return data;
}
