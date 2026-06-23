/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0F1F35',
        paper: '#F6F8FB',
        panel: '#FFFFFF',
        hairline: '#DCE3EE',
        muted: '#5B6B82',
        accent: '#1B4F91',
        accentSoft: '#E7EEF9',
        accentDeep: '#0D335E',
        gold: '#C9A227',
        sidebar: '#0A2342',
        sidebarSoft: '#123764',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        soft: '0 1px 2px rgba(15, 31, 53, 0.08)',
      },
    },
  },
  plugins: [],
}
