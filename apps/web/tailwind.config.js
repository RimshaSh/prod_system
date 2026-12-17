/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sev1: "#b91c1c",
        sev2: "#ea580c",
        sev3: "#ca8a04",
        sev4: "#2563eb",
      },
    },
  },
  plugins: [],
};
