import type { Config } from 'tailwindcss'

export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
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
          criticalBg: '#FEECEC',
          criticalText: '#DC2626',
          highBg: '#FFF3E8',
          highText: '#EA580C',
          mediumBg: '#FEF9E8',
          mediumText: '#D97706',
          lowBg: '#EAF8F2',
          lowText: '#16A34A',
        },
        gray: {
          50: '#F7F9FB',
          200: '#E2E8F0',
          300: '#E8EDF2',
          500: '#64748B',
          900: '#111827',
        }
      },
    },
  },
  plugins: [],
} satisfies Config
