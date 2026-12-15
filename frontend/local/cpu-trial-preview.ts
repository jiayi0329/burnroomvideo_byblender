import type { Connect, Plugin } from 'vite'
import { readFile, realpath, mkdir, appendFile } from 'node:fs/promises'
import { resolve, relative, isAbsolute } from 'node:path'
import { createHash, randomUUID } from 'node:crypto'
import { requestLog } from './readonly-proxy.ts'

export async function verifiedCpuArtifact(receiptPath: string, projectRoot: string) {
  const base = await realpath(resolve(projectRoot, 'data/cpu'))
  const receipt = await realpath(resolve(receiptPath))
  const within = (path: string) => {
    const rel = relative(base, path)
    return rel !== '' && !rel.startsWith('..') && !isAbsolute(rel)
  }
  if (!within(receipt)) throw Error('cpu_preview_path_rejected')
  const record = JSON.parse(await readFile(receipt, 'utf8'))
  if (
    record.scope !== 'readonly_existing_cpu_trial_evidence' ||
    record.artifact_sha_verified !== true
  )
    throw Error('cpu_preview_receipt_invalid')
  const path = await realpath(record.glb)
  if (!within(path) || relative(resolve(receipt, '..'), path).startsWith('..'))
    throw Error('cpu_preview_path_rejected')
  const bytes = await readFile(path)
  const sha = createHash('sha256').update(bytes).digest('hex')
  const entry = record.outputs?.find((p: { file: string }) => p.file === 'scene.glb')
  if (!entry || sha !== entry.sha256 || bytes.length !== entry.size_bytes)
    throw Error('cpu_preview_sha_mismatch')
  return {
    bytes,
    manifest: {
      scope: 'existing_real_cpu_trial_readonly',
      static_scan: record.checks.static_no_engineering_objects === true,
      file: 'scene.glb',
      sha256: sha,
      size_bytes: bytes.length,
      blender_version: record.checks.blender_version,
      expected_triangles: record.checks.snapshot.triangle_count,
      source_transmission: record.checks.transmission_factors,
      new_build_started: false,
      production_api_connected: false,
    },
  }
}

export function cpuTrialPreview(receiptPath: string, projectRoot: string): Plugin {
  const middleware: Connect.NextHandleFunction = async (req, res, next) => {
    if (!req.url?.startsWith('/local-cpu-trial/')) return next()
    const trace = randomUUID(),
      started = performance.now()
    let ok = false
    res.setHeader('X-Trace-ID', trace)
    res.setHeader('Cache-Control', 'no-store')
    res.setHeader('X-Content-Type-Options', 'nosniff')
    res.on('finish', () => {
      const folder = resolve(projectRoot, 'data/logs/operations')
      void mkdir(folder, { recursive: true })
        .then(() =>
          appendFile(
            resolve(folder, `cpu-preview-${process.pid}.jsonl`),
            JSON.stringify(
              requestLog(
                trace,
                ok,
                performance.now() - started,
                req.method,
                undefined,
                undefined,
                'frontend.asset_read',
              ),
            ) + '\n',
          ),
        )
        .catch(() => {})
    })
    if (
      !/^(127\.0\.0\.1|localhost)(:\d+)?$/.test(req.headers.host ?? '') ||
      !['GET', 'HEAD'].includes(req.method ?? '') ||
      !['/local-cpu-trial/manifest', '/local-cpu-trial/scene.glb'].includes(req.url)
    ) {
      res.statusCode = 403
      res.end('cpu_preview_route_rejected')
      return
    }
    try {
      if (!receiptPath) throw Error('cpu_preview_not_configured')
      const artifact = await verifiedCpuArtifact(receiptPath, projectRoot)
      const binary = req.url.endsWith('.glb')
      const body = binary ? artifact.bytes : Buffer.from(JSON.stringify(artifact.manifest))
      res.setHeader(
        'Content-Type',
        binary ? 'model/gltf-binary' : 'application/json; charset=utf-8',
      )
      res.setHeader('Content-Length', body.length)
      res.setHeader('X-Asset-SHA256', artifact.manifest.sha256)
      ok = true
      res.end(req.method === 'HEAD' ? undefined : body)
    } catch {
      res.statusCode = 409
      res.end('cpu_preview_unavailable_or_changed')
    }
  }
  return {
    name: 'readonly-real-cpu-trial',
    configureServer(server) {
      server.middlewares.use(middleware)
    },
  }
}
