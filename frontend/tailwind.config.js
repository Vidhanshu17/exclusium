/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Archivo Black"', "sans-serif"],
        sans: ['"Space Grotesk"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      boxShadow: {
        neo: "4px 4px 0px 0px #18181B",
        "neo-sm": "2px 2px 0px 0px #18181B",
        "neo-lg": "6px 6px 0px 0px #18181B",
      },
    },
  },
  plugins: [],
};