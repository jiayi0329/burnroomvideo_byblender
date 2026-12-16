import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'
import { modelAssetProxy } from './local/model-asset-proxy.ts'

export default defineConfig({
  appType: 'spa',
  plugins: [
    react(),
    tailwindcss(),
    modelAssetProxy({ ROOM_API_TARGET: 'http://127.0.0.1:4176' }),
    {
      name: 'asset-flow-verification-entry',
      configureServer(server) {
        server.middlewares.use((req, _res, next) => {
          if (/^\/(processing|scenes)(\?|$)/.test(req.url ?? ''))
            req.url = '/verification/asset-flow.html'
          next()
        })
      },
    },
  ],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: '127.0.0.1', port: 4177, strictPort: true },
})
