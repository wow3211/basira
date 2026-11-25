import { apiClient } from "./client";

// UC01/02 - search assets already in our database
export async function searchAssets(query) {
  const { data } = await apiClient.get("/api/assets/search", { params: { q: query } });
  return data;
}

// Turns what the person typed ("apple", "ابل", "s&p 500") into ticker
// candidates. `remote` lets the server spend one Alpha Vantage SYMBOL_SEARCH
// call when its own list has no match - only set on an actual submit, never
// while typing, because the free tier is 25 requests/day.
export async function resolveSymbol(query, remote = false) {
  const { data } = await apiClient.get("/api/assets/resolve", { params: { q: query, remote } });
  return data;
}

// UC02 - read a known asset's detail (profile + recent prices + financials).
// `lang` ("ar" | "en") picks the language of the generated explanations.
export async function getAsset(ticker, lang = "ar") {
  const { data } = await apiClient.get(`/api/assets/${encodeURIComponent(ticker)}`, { params: { lang } });
  return data;
}

// UC04 - fetch a ticker from Alpha Vantage right now and store it, for when
// it isn't in our database yet (or the user wants the latest data).
export async function refreshAsset(ticker, lang = "ar") {
  const { data } = await apiClient.post(`/api/assets/${encodeURIComponent(ticker)}/refresh`, null, {
    params: { lang },
  });
  return data;
}

// Tries the fast path first (already in our DB); falls back to a live
// Alpha Vantage fetch only when we don't have it yet, so a repeat search
// for the same ticker doesn't re-hit the external API (and its rate limit)
// every time.
export async function getOrFetchAsset(ticker, lang = "ar") {
  try {
    return await getAsset(ticker, lang);
  } catch (error) {
    if (error.response?.status === 404) {
      return await refreshAsset(ticker, lang);
    }
    throw error;
  }
}

// AI company brief (Claude). Cached on the server per language; `force`
// asks for a fresh one. Returns { available, brief, cached, error? }.
export async function getBrief(ticker, lang = "ar", force = false) {
  const { data } = await apiClient.get(`/api/assets/${encodeURIComponent(ticker)}/brief`, {
    params: { lang, force },
    timeout: 120000,
  });
  return data;
}

// Closing prices for the chart range buttons: "3m" | "6m" | "1y" | "5y" | "max".
export async function getHistory(ticker, range = "1y") {
  const { data } = await apiClient.get(`/api/assets/${encodeURIComponent(ticker)}/history`, { params: { range } });
  return data;
}

// Current price on paid Alpha Vantage plans ({available, quote}); cached on the server for 60 s.
export async function getQuote(ticker) {
  const { data } = await apiClient.get(`/api/assets/${encodeURIComponent(ticker)}/quote`);
  return data;
}
