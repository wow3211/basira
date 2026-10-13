import { apiClient } from "./client";

// UC01/02 - search assets already in our database
export async function searchAssets(query) {
  const { data } = await apiClient.get("/api/assets/search", { params: { q: query } });
  return data;
}

// UC02 - read a known asset's detail (profile + recent prices + financials)
export async function getAsset(ticker) {
  const { data } = await apiClient.get(`/api/assets/${encodeURIComponent(ticker)}`);
  return data;
}

// UC04 - fetch a ticker from Alpha Vantage right now and store it, for when
// it isn't in our database yet (or the user wants the latest data).
export async function refreshAsset(ticker) {
  const { data } = await apiClient.post(`/api/assets/${encodeURIComponent(ticker)}/refresh`);
  return data;
}

// Tries the fast path first (already in our DB); falls back to a live
// Alpha Vantage fetch only when we don't have it yet, so a repeat search
// for the same ticker doesn't re-hit the external API (and its rate limit)
// every time.
export async function getOrFetchAsset(ticker) {
  try {
    return await getAsset(ticker);
  } catch (error) {
    if (error.response?.status === 404) {
      return await refreshAsset(ticker);
    }
    throw error;
  }
}
