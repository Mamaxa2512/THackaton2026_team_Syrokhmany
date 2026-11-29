import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import basicSsl from '@vitejs/plugin-basic-ssl'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

const useHttps = process.env.VITE_HTTPS === 'true'
const proxyTarget = process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'
const isRemoteProxy =
  !proxyTarget.includes('127.0.0.1') && !proxyTarget.includes('localhost')

// https://vite.dev/config/
export default defineConfig({
  devtools: false,
  server: {
    allowedHosts: true,
    proxy: {
      '/api': { target: proxyTarget, changeOrigin: isRemoteProxy },
      '/health': { target: proxyTarget, changeOrigin: isRemoteProxy },
    },
  },
  plugins: [
    ...(useHttps ? [basicSsl()] : []),
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: 'auto',
      devOptions: {
        enabled: true,
        type: 'module',
        navigateFallback: 'index.html',
        suppressWarnings: true,
      },
      includeAssets: [
        'favicon.svg',
        'apple-touch-icon.png',
        'pwa-192x192.png',
        'pwa-512x512.png',
        'pwa-maskable-512x512.png',
        'screenshot-mobile.png',
        'screenshot-desktop.png',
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
        display_override: ['standalone', 'minimal-ui'],
        orientation: 'portrait',
        start_url: '/?source=pwa',
        scope: '/',
        categories: ['productivity', 'business'],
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
        screenshots: [
          {
            src: '/screenshot-mobile.png',
            sizes: '540x960',
            type: 'image/png',
            form_factor: 'narrow',
            label: 'DT Events mobile schedule and event cards',
          },
          {
            src: '/screenshot-desktop.png',
            sizes: '1280x720',
            type: 'image/png',
            form_factor: 'wide',
            label: 'DT Events desktop event hub',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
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
