/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        basira: {
          navy: "rgb(var(--basira-navy) / <alpha-value>)",
          "navy-light": "rgb(var(--basira-navy-light) / <alpha-value>)",
          cream: "rgb(var(--basira-cream) / <alpha-value>)",
          "cream-dim": "rgb(var(--basira-cream-dim) / <alpha-value>)",
          ink: "rgb(var(--basira-ink) / <alpha-value>)",
          gold: "rgb(var(--basira-gold) / <alpha-value>)",
        },
      },
      boxShadow: {
        basira: "0 24px 70px rgba(12, 18, 35, 0.22)",
        "basira-soft": "0 12px 36px rgba(12, 18, 35, 0.12)",
      },
      fontFamily: { arabic: ["'Noto Kufi Arabic'", "Tahoma", "sans-serif"], display: ["'Playfair Display'", "Georgia", "serif"] },
    },
  },
  plugins: [],
};
