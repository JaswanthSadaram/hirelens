import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Same-origin /api calls in development, so the backend needs no CORS setup
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
