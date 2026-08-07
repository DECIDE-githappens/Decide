/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          primary: '#10B7B5',
          dark: '#0D8F8D',
          light: '#DFF8F7',
        },
        status: {
          criticalBg: '#FEE2E2',
          criticalText: '#DC2626',
          highBg: '#FFEDD5',
          highText: '#EA580C',
          mediumBg: '#FEF3C7',
          mediumText: '#D97706',
          lowBg: '#DCFCE7',
          lowText: '#16A34A',
        },
        decide: {
          bg: '#F7F9FB',
          card: '#FFFFFF',
          border: '#E8EDF2',
          teal: {
            bg: '#DFF8F7',
            text: '#0D8F8D',
            brand: '#10B7B5',
            hover: '#0D8F8D',
          },
        },
      },
    },
  },
  plugins: [],
};
