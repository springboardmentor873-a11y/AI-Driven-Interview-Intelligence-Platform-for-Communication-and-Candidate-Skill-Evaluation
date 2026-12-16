import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000', changeOrigin: true } },
  },
  build: {
    chunkSizeWarningLimit: 300,
    assetsInlineLimit: 0, // fonts and images ship as files, so the CSP needs no data: fonts
    rollupOptions: {
      output: {
        // Long-lived vendor chunks: app releases do not invalidate the cached libraries.
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (/react-dom|scheduler|react-router|[\\/]react[\\/]/.test(id)) return 'react'
          if (id.includes('framer-motion') || id.includes('motion-')) return 'motion'
          if (id.includes('@phosphor-icons')) return 'icons'
          if (id.includes('zod') || id.includes('axios')) return 'data'
          return undefined
        },
      },
    },
  },
})
