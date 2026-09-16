/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        // Extracted directly from the Basira logo (navy background, cream ink).
        // Keeping these as the single source of truth for brand color means
        // every screen automatically matches the logo instead of drifting.
        basira: {
          navy: "#212842",      // primary background / dark surfaces
          "navy-light": "#2b3454", // slightly raised cards/panels on navy
          cream: "#E7D8C5",     // primary text-on-navy, icon strokes, accents
          "cream-dim": "#B8AC9B", // secondary/muted text on navy
          ink: "#1A2036",       // deepest shade, for depth/shadows
        },
      },
      fontFamily: {
        arabic: ["'Noto Kufi Arabic'", "Tahoma", "sans-serif"],
      },
    },
  },
  plugins: [],
}
