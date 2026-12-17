import { defineConfig, mergeConfig, type Plugin } from 'vite'
import base from './vite.config.ts'

// Recovery is GET/HEAD only, regardless of persisted local switches.
const guard: Plugin = {
  name: 'asset-recovery-readonly',
  enforce: 'pre',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      if (req.url?.startsWith('/api/') && !['GET', 'HEAD'].includes(req.method ?? '')) {
        res.statusCode = 403
        res.setHeader('Content-Type', 'application/json')
        res.end(JSON.stringify({ detail: { code: 'recovery_readonly' } }))
        return
      }
      next()
    })
  },
}
export default defineConfig(env => mergeConfig(base(env), {
  plugins: [guard], server: { port: 5184, strictPort: true },
}))
