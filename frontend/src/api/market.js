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

// A group of companies compared on official quarterly figures (SEC filings),
// explained by the AI. Returns { data, brief, available, cached?, error? }.
export async function getSectorStudy(group = "ai_giants", lang = "ar", force = false) {
  const { data } = await apiClient.get("/api/market/study", { params: { group, lang, force }, timeout: 180000 });
  return data;
}

// Crisis radar: current crises from world news, the stocks each can hurt or
// help (with the reason) and how they behaved in a similar past crisis.
export async function getCrisisRadar(lang = "ar", force = false) {
  const { data } = await apiClient.get("/api/market/crises", { params: { lang, force }, timeout: 180000 });
  return data;
}
