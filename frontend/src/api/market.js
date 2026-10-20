import { apiClient } from "./client";

// "What is happening in the world" - AI brief of world/economy news.
// Returns { available, brief, cached, headlines?, error? }.
export async function getMarketBrief(lang = "ar", force = false) {
  const { data } = await apiClient.get("/api/market/brief", { params: { lang, force }, timeout: 120000 });
  return data;
}
