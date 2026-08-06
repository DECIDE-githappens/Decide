/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        decide: {
          bg: '#F7F9FB',
          card: '#FFFFFF',
          border: '#E8EDF2',
          teal: {
            bg: '#DFF8F7',
            text: '#0D8F8D',
            brand: '#10B7B5',
            hover: '#0D8F8D',
          }
        }
      }
    },
  },
  plugins: [],
}
