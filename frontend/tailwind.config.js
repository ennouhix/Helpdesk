/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      colors: {
        // Palette « Atelier » : pétrole profond, lisible et distinctif (inspiration Linear / Zendesk / Intercom)
        brand: {
          50: '#f1f9f8',
          100: '#dff2f0',
          200: '#bfe5e1',
          300: '#91cfc9',
          400: '#5cb2ac',
          500: '#349791',
          600: '#1f7d78',
          700: '#1a6562',
          800: '#19514f',
          900: '#184442',
          950: '#072827',
        },
        ink: {
          DEFAULT: '#0d1f1e',
          800: '#122a28',
          700: '#1b3a37',
          600: '#2a514d',
          500: '#3e6a66',
          400: '#6b9692',
          300: '#a3bfbc',
        },
        canvas: '#f4f4ef',
        paper: '#fbfbf8',
      },
      boxShadow: {
        xs: '0 1px 2px 0 rgb(16 24 40 / 0.04)',
        card: '0 1px 2px rgb(16 24 40 / 0.04), 0 2px 6px -2px rgb(16 24 40 / 0.04)',
        pop: '0 16px 40px -12px rgb(16 24 40 / 0.22), 0 4px 12px -4px rgb(16 24 40 / 0.08)',
      },
      keyframes: {
        'fade-in': { from: { opacity: '0', transform: 'translateY(4px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        'slide-in': { from: { opacity: '0', transform: 'translateX(16px)' }, to: { opacity: '1', transform: 'translateX(0)' } },
      },
      animation: {
        'fade-in': 'fade-in .18s ease-out',
        'slide-in': 'slide-in .2s ease-out',
      },
    },
  },
  plugins: [],
}
