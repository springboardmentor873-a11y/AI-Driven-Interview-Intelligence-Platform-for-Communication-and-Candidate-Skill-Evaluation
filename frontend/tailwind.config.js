/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0d0b24",
        surface: "#1b1845",
        brand: { 400: "#c084fc", 500: "#9d4edd", 600: "#7b2ff7" },
        glow: { violet: "#4c2a8a", magenta: "#7a2a7a" },
      },
      backgroundImage: {
        "hero-glow": "linear-gradient(135deg, #5b21b6 0%, #9d174d 55%, #0e7490 100%)",
        "btn-brand": "linear-gradient(90deg, #7b2ff7, #e0338a)",
        "text-accent": "linear-gradient(90deg, #22d3ee, #c084fc, #fb7185, #fbbf24)",
      },
      boxShadow: {
        glow: "0 10px 30px -5px rgba(139,61,240,0.5)",
        card: "0 1px 0 0 rgba(255,255,255,0.05) inset, 0 24px 48px -28px rgba(0,0,0,0.8)",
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