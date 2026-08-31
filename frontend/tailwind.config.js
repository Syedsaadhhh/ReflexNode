/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        reflex: {
          bg: '#0a0c10',
          surface: '#11141a',
          card: '#161a22',
          border: '#242b35',
          borderHover: '#323c4a',
          text: '#f0f3f6',
          muted: '#8b949e',
          subtle: '#484f58',
          accent: '#3b82f6',
          amber: '#f59e0b',
          amberBg: 'rgba(245, 158, 11, 0.1)',
          red: '#ef4444',
          redBg: 'rgba(239, 68, 68, 0.1)',
          green: '#10b981',
          greenBg: 'rgba(16, 185, 129, 0.1)',
          cyan: '#06b6d4',
        }
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Menlo', 'Monaco', 'Courier New', 'monospace'],
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
