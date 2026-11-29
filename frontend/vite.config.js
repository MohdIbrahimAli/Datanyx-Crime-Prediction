import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import process from 'node:process'
import { defineConfig } from 'vite'

const backend = 'http://127.0.0.1:8000'

// https://vite.dev/config/
// Vite DevTools overlay is opt-in (VITE_DEVTOOLS=1) so its toasts never show during a demo.
const devtools = process.env.VITE_DEVTOOLS === '1' ? { devtools: { apply: 'serve' } } : {}

export default defineConfig({
  ...devtools,
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': { target: backend, changeOrigin: true },
      '/static': { target: backend, changeOrigin: true },
    },
  },
})
