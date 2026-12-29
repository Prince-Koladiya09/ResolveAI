import { defineConfig } from 'vitest/config'

const target = process.env.API_TARGET || 'http://127.0.0.1:8100'
export default defineConfig({
  server: { proxy: { '/health': target, '/api': target }, strictPort: true },
  test: { environment: 'jsdom' },
})
