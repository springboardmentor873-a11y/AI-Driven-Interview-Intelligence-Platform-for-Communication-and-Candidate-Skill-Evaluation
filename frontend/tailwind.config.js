/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["'Plus Jakarta Sans'", "'Inter'", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono'", "monospace"],
      },
      colors: {
        ocean: {
          deep: "#063456",
          mid: "#2D739F",
          sky: "#61ABC9",
          ice: "#D5EFF7",
          mist: "#F2F8FB",
          canvas: "#F8FBFD",
        },
        blush: {
          DEFAULT: "#FBEDEA",
          soft: "#FDF6F4",
          border: "#F1D3CD",
          deep: "#9A4234",
        },
        ink: {
          primary: "#163047",
          secondary: "#536678",
          muted: "#7B8E9F",
        },
        line: {
          DEFAULT: "#E1E9EF",
          subtle: "#EEF3F7",
          strong: "#C7D6E2",
        },
        brand: {
          50: "#F2F8FB",
          100: "#D5EFF7",
          200: "#B2DFEE",
          300: "#82C6E0",
          400: "#61ABC9",
          500: "#2D739F",
          600: "#063456",
          700: "#052B48",
          800: "#042138",
          900: "#031829",
          950: "#02101C",
        },
      },
      borderRadius: {
        xl: "0.75rem",
        "2xl": "1rem",
        "3xl": "1.25rem",
      },
      boxShadow: {
        subtle: "0 1px 2px 0 rgba(6, 52, 86, 0.04)",
        card: "0 2px 8px -2px rgba(6, 52, 86, 0.05), 0 1px 3px 0 rgba(6, 52, 86, 0.04)",
        elevated: "0 12px 28px -6px rgba(6, 52, 86, 0.10), 0 4px 10px -4px rgba(6, 52, 86, 0.05)",
        hero: "0 24px 48px -12px rgba(6, 52, 86, 0.12), 0 8px 20px -6px rgba(45, 115, 159, 0.08)",
        modal: "0 28px 60px -15px rgba(6, 52, 86, 0.28)",
      },
    },
  },
  plugins: [],
};
