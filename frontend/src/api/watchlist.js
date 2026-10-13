import { apiClient } from "./client";

// UC06 - Manage Watchlist
export async function getWatchlist() {
  const { data } = await apiClient.get("/api/watchlist");
  return data;
}

export async function addToWatchlist(ticker) {
  const { data } = await apiClient.post(`/api/watchlist/${encodeURIComponent(ticker)}`);
  return data;
}

export async function removeFromWatchlist(ticker) {
  await apiClient.delete(`/api/watchlist/${encodeURIComponent(ticker)}`);
}
