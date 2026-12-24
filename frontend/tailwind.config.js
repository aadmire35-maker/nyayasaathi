/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f4f9',
          100: '#dce5f2',
          200: '#b8cbe4',
          300: '#89a7cf',
          400: '#5b82b5',
          500: '#396296',
          600: '#274b7a',
          700: '#1e3a5f',
          800: '#162c49',
          900: '#0f1f36',
          950: '#091426',
        },
        gold: {
          400: '#e0b84f',
          500: '#c99b2e',
          600: '#a67d1e',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Noto Sans Kannada', 'Noto Sans Devanagari', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
