/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#170714",
        surface: "#14040f",
        brand: { 400: "#f062b0", 500: "#c41e7a", 600: "#9d1766" },
        glow: { violet: "#6b1455", magenta: "#8a1259" },
      },
      backgroundImage: {
        "hero-glow": "linear-gradient(135deg, #12030f 0%, #2a0726 55%, #4a0a2c 100%)",
        "btn-brand": "linear-gradient(90deg, #9d1766, #e0306f)",
        "text-accent": "linear-gradient(90deg, #e9a8ff, #ff6fb5, #ff8a8a)",
      },
      boxShadow: {
        glow: "0 10px 30px -5px rgba(196, 30, 122,0.5)",
        card: "0 1px 0 0 rgba(255,255,255,0.08) inset, 0 22px 40px -14px rgba(0,0,0,0.75)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "none" },
        },
        float: {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-16px)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.6s ease-out both",
        float: "float 10s ease-in-out infinite",
      },
      borderRadius: { "4xl": "2rem" },
      fontFamily: { sans: ['"Plus Jakarta Sans"', "sans-serif"] },
    },
  },
  plugins: [],
};