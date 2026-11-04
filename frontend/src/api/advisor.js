import { apiClient } from "./client";

// Experimental AI advisor (admin-only lab).
export async function askAdvisor(ticker, horizon = 6, lang = "ar") {
  const { data } = await apiClient.post(`/api/advisor/${encodeURIComponent(ticker)}`, null, { params: { horizon, lang }, timeout: 180000 });
  return data;
}

export async function getAdvisorCalls() {
  const { data } = await apiClient.get("/api/advisor/calls");
  return data;
}

export async function deleteAdvisorCall(id) {
  await apiClient.delete(`/api/advisor/calls/${id}`);
}

// How the methods of Graham, Buffett, Lynch and Templeton look at a stock (no AI, nothing stored).
export async function getInvestorLenses(ticker) {
  const { data } = await apiClient.get(`/api/advisor/lenses/${encodeURIComponent(ticker)}`);
  return data;
}
