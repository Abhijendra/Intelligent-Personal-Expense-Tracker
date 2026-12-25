import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// During development, API calls are forwarded to FastAPI. The browser only
// ever sees one address, so the login cookie works without extra setup.
const API_URL = process.env.API_URL ?? 'http://localhost:5003'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': API_URL } },
  test: { environment: 'jsdom', setupFiles: './src/test/setup.ts' },
})
