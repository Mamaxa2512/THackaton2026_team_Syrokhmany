import { readFileSync } from 'node:fs'
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import basicSsl from '@vitejs/plugin-basic-ssl'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

const useHttps = process.env.VITE_HTTPS === 'true'
const certPath = process.env.VITE_SSL_CERT
const keyPath = process.env.VITE_SSL_KEY

if (Boolean(certPath) !== Boolean(keyPath)) {
  throw new Error('Set both VITE_SSL_CERT and VITE_SSL_KEY to use a trusted HTTPS certificate.')
}

if ((certPath || keyPath) && !useHttps) {
  throw new Error('VITE_SSL_CERT and VITE_SSL_KEY require VITE_HTTPS=true.')
}

const customHttps =
  certPath && keyPath
    ? { cert: readFileSync(certPath), key: readFileSync(keyPath) }
    : undefined

// https://vite.dev/config/
export default defineConfig({
  server: {
    ...(customHttps ? { https: customHttps } : {}),
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
      '/health': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
  plugins: [
    ...(useHttps && !customHttps ? [basicSsl()] : []),
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      devOptions: {
        enabled: true,
      },
      includeAssets: [
        'favicon.svg',
        'apple-touch-icon.png',
        'pwa-192x192.png',
        'pwa-512x512.png',
        'pwa-maskable-512x512.png',
      ],
      manifest: {
        id: '/',
        name: 'DT Events — Deutsche Telekom',
        short_name: 'DT Events',
        description:
          'Mobile-first event planner, personal agenda, offline QR pass, and organizer tools for Deutsche Telekom events.',
        theme_color: '#E20074',
        background_color: '#f3f4f8',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        scope: '/',
        icons: [
          {
            src: '/pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: '/pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any',
          },
          {
            src: '/pwa-maskable-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
        importScripts: ['/push-sw.js'],
        navigateFallback: '/index.html',
        navigateFallbackDenylist: [/^\/api\//, /^\/health$/],
      },
    }),
  ],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
})
