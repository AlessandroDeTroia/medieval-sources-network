// Collaudo dell'interfaccia. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516)
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  test: {
    environment: 'jsdom',
    setupFiles: ['tests/setup.ts'],
    css: false,
    include: ['tests/**/*.test.ts'],
    reporters: ['default', 'json'],
    outputFile: { json: 'reports/vitest.json' },
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,vue}'],
      exclude: ['src/main.ts', 'src/avvio.ts'],
      reporter: ['text', 'html', 'json-summary'],
      reportsDirectory: 'coverage',
      // soglia attuale 70%; traguardo 95% (vedi docs/collaudo.md)
      thresholds: { lines: 70, statements: 70, functions: 70, branches: 70 },
    },
  },
})
