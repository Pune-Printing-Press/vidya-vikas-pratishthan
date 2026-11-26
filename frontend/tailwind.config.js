/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#23408E",
          dark: "#1B3274",
        },
      },
    },
  },
  plugins: [],
};
