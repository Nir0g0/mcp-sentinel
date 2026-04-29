/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0b0d10",
        panel: "#13161b",
        edge: "#1f242c",
        accent: "#5eead4",
      },
    },
  },
  plugins: [],
};
