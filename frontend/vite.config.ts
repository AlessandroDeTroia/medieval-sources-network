// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': process.env.MSN_API ?? 'http://localhost:8000',
      '/admin': process.env.MSN_API ?? 'http://localhost:8000',
      '/static': process.env.MSN_API ?? 'http://localhost:8000',
    },
  },
})
