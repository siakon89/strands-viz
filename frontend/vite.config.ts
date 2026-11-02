import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// `strands-viz serve` listens on 8765. Proxying /api keeps the dev server same-origin (no CORS setup).
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8765' } },
  test: { environment: 'node' },
})
