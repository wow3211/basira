// US stocks are shown in dollars ($) and Saudi (Tadawul) stocks in riyals
// (SAR); the API tells us which via the asset's `currency`.
export function formatMoney(value, currency = "USD") {
  if (value === null || value === undefined) return "—";
  const text = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(value);
  return currency === "SAR" ? `SAR ${text}` : `$${text}`;
}
