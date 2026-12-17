import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { assetAcceptanceGuard } from './local/asset-acceptance-guard'
import { modelAssetProxy } from './local/model-asset-proxy'
import { readonlyProxy } from './local/readonly-proxy'

export default defineConfig(() => {
  const path = process.env.ASSET_ACCEPTANCE_PLAN, expected = process.env.ASSET_ACCEPTANCE_PLAN_SHA
  if (!path || !expected) throw Error('Explicit reviewed acceptance plan required')
  const sha = (raw: Buffer) => createHash('sha256').update(raw).digest('hex')
  const raw = readFileSync(path)
  if (sha(raw) !== expected) throw Error('Acceptance plan SHA changed')
  const plan = JSON.parse(raw.toString('utf8')), folder = dirname(path), root = resolve('..')
  for (const [name, hash] of Object.entries(plan.sources)) if (sha(readFileSync(resolve(root, name))) !== hash) throw Error('Reviewed source changed')
  const bytes = readFileSync(resolve(folder, 'browser-scope.json'))
  if (sha(bytes) !== plan.materials['browser-scope.json']) throw Error('Browser scope changed')
  const scope = JSON.parse(bytes.toString('utf8'))
  const env = { ROOM_API_TARGET: scope.api_target, ROOM_MINIO_TUNNEL: 'http://127.0.0.1:19000', ROOM_SPATIAL_CONTEXT_ENABLED: '1',
    ROOM_ASSET_UPLOAD_ENABLED: '1', ROOM_ASSET_DELETE_ENABLED: '1', ROOM_SPATIAL_PROCESS_ENABLED: '1', ROOM_SCENE_BUILD_ENABLED: '1',
    ROOM_TEST_SUBMIT_ENABLED: '0', ROOM_V15_SUBMIT_ENABLED: '0', ROOM_V15_CONTROLLED_SUBMIT_ENABLED: '0' }
  return { plugins: [react(), tailwindcss(), assetAcceptanceGuard(scope, expected), modelAssetProxy(env), readonlyProxy(env)],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: { host: '127.0.0.1', port: 5183, strictPort: true } }
})
