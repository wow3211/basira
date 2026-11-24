import { apiClient } from "./client";

// Basira assistant: one question plus the recent conversation; the answer
// comes back with the sources it used.
export async function askAssistant(message, history, lang = "ar", ticker = null) {
  const { data } = await apiClient.post("/api/chat", { message, history, lang, ticker }, { timeout: 120000 });
  return data;
}
