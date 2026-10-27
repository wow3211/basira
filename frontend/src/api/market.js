import { apiClient } from "./client";

// "What is happening in the world" - AI brief of world/economy news.
// Returns { available, brief, cached, headlines?, error? }.
export async function getMarketBrief(lang = "ar", force = false) {
  const { data } = await apiClient.get("/api/market/brief", { params: { lang, force }, timeout: 120000 });
  return data;
}

// World headlines for one sector (or all), with per-sector counts for the chips.
export async function getMarketNews(sector = null, lang = "ar") {
  const { data } = await apiClient.get("/api/market/news", { params: { sector: sector || undefined, lang } });
  return data;
}

// The signed-in user's watchlist grouped by industry, each with its latest headlines.
export async function getWatchlistNews(lang = "ar") {
  const { data } = await apiClient.get("/api/market/watchlist-news", { params: { lang } });
  return data;
}
