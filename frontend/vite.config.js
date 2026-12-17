import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const server = {
  host: '127.0.0.1',
  strictPort: true,
  proxy: Object.fromEntries(
    ['/api', '/docs', '/openapi.json'].map((path) => [path, 'http://127.0.0.1:8000']),
  ),
}
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server,
  preview: server,
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          charts: ['recharts'],
        },
      },
    },
  },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.js'], testTimeout: 60000 },
})
