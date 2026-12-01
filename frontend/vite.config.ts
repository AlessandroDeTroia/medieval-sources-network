// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // versione dimostrativa: percorsi relativi, così funziona da qualunque cartella o hosting statico
  base: process.env.VITE_STATIC === '1' ? './' : '/',
  server: {
    proxy: {
      '/api': process.env.MSN_API ?? 'http://localhost:8000',
      '/admin': process.env.MSN_API ?? 'http://localhost:8000',
      '/static': process.env.MSN_API ?? 'http://localhost:8000',
    },
  },
})
