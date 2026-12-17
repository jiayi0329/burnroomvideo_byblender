import type { Connect, Plugin } from 'vite'
import { createHash, randomUUID } from 'node:crypto'
import { readFile, mkdir, open, appendFile, access } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { requestLog } from './readonly-proxy'

export interface AcceptanceOperation {
  id: string; method: string; path: string; key?: string; json?: unknown
  bytes_sha256?: string; size_bytes?: number; response_id?: string; response_field?: string
}
export interface AcceptanceScope {
  window_id: string; origin: string; api_target: string; expires_after_seconds: number
  ledger_directory: string; window_receipt: string; disabled_file: string
  operations: AcceptanceOperation[]
}
const digest = (raw: Buffer) => createHash('sha256').update(raw).digest('hex')
export function canonical(value: unknown): string {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']'
  if (value && typeof value === 'object') return '{' + Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => JSON.stringify(k) + ':' + canonical(v)).join(',') + '}'
  return JSON.stringify(value)
}
export function validateWrite(scope: AcceptanceScope, method: string, path: string, key: string | undefined, body: Buffer) {
  const operation = scope.operations.find(o => o.method === method && o.path === path && o.key === key)
  if (!operation) throw Error('acceptance_operation_not_reviewed')
  if (operation.bytes_sha256) {
    if (body.length !== operation.size_bytes || digest(body) !== operation.bytes_sha256) throw Error('acceptance_input_changed')
  } else if (canonical(JSON.parse(body.toString('utf8'))) !== canonical(operation.json)) throw Error('acceptance_payload_changed')
  return operation
}
export async function claimOperation(directory: string, operation: AcceptanceOperation) {
  if (!/^[a-z_]+$/.test(operation.id)) throw Error('acceptance_operation_invalid')
  await mkdir(directory, { recursive: true })
  const file = await open(join(directory, operation.id + '.json'), 'wx')
  try { await file.writeFile(JSON.stringify({ operation: operation.id, requested_at: new Date().toISOString(), automatic_retry: false })) } finally { await file.close() }
}
export function assertOpenWindow(scope: AcceptanceScope, receipt: Record<string, unknown>, planSha: string, now = Date.now()) {
  const opened = receipt.opened_at_epoch
  if (receipt.window_configured !== true || receipt.mode !== 'open' || receipt.window_id !== scope.window_id || receipt.plan_sha256 !== planSha || typeof opened !== 'number' || !Number.isFinite(opened)
      || now < opened * 1000 - 30000 || now > (opened + scope.expires_after_seconds) * 1000) throw Error('acceptance_window_not_open_or_expired')
}
async function exists(path: string) { try { await access(path); return true } catch { return false } }

export function assetAcceptanceGuard(scope: AcceptanceScope, planSha: string): Plugin {
  if (scope.origin !== 'http://127.0.0.1:5183' || scope.api_target !== 'http://172.25.76.201:8000' || scope.operations.length !== 9) throw Error('Invalid reviewed acceptance target')
  const middleware: Connect.NextHandleFunction = async (req, res, next) => {
    const url = new URL(req.url ?? '/', scope.origin), method = req.method ?? 'GET'
    if (!url.pathname.startsWith('/api/') || ['GET', 'HEAD'].includes(method)) return next()
    const trace = randomUUID(), started = performance.now()
    let ok = false, requestId: string | undefined, jobId: string | undefined
    res.setHeader('X-Trace-ID', trace);res.setHeader('Cache-Control', 'no-store')
    const fail = (status: number, code: string) => { res.statusCode = status;res.setHeader('Content-Type', 'application/json');res.end(JSON.stringify({ detail: { code }, trace_id: trace })) }
    const operationName = url.pathname.includes('/scene-builds') ? 'frontend.scene_build' : url.pathname.includes('/spatial-') ? 'frontend.spatial_operation' : method === 'DELETE' ? 'frontend.asset_delete' : 'frontend.asset_upload'
    res.on('finish', () => {
      const directory = resolve('../data/logs/operations')
      void mkdir(directory, { recursive: true }).then(() => appendFile(join(directory, `asset-acceptance-${process.pid}.jsonl`), JSON.stringify(requestLog(trace, ok, performance.now() - started, method, requestId, jobId, operationName)) + '\n')).catch(() => {})
    })
    try {
      if (req.headers.host !== '127.0.0.1:5183' || req.headers.origin !== scope.origin || url.search || !url.pathname.startsWith('/api/model-assets')) return fail(403, 'acceptance_route_rejected')
      if (await exists(scope.disabled_file)) return fail(403, 'acceptance_window_locally_closed')
      assertOpenWindow(scope, JSON.parse(await readFile(scope.window_receipt, 'utf8')), planSha)
      const chunks: Buffer[] = [];let size = 0
      const maximum = Math.max(...scope.operations.map(o => o.size_bytes ?? 8192))
      req.setTimeout(15000, () => req.destroy())
      for await (const chunk of req) { const bytes = Buffer.from(chunk);size += bytes.length;if (size > maximum) return fail(413, 'acceptance_input_limit');chunks.push(bytes) }
      const body = Buffer.concat(chunks)
      const key = typeof req.headers['idempotency-key'] === 'string' ? req.headers['idempotency-key'] : undefined
      const operation = validateWrite(scope, method, url.pathname, key, body)
      await claimOperation(scope.ledger_directory, operation)
      const upstream = await fetch(new URL(url.pathname, scope.api_target), {
        method, body, redirect: 'error', signal: AbortSignal.timeout(300000),
        headers: { 'Content-Type': String(req.headers['content-type'] ?? 'application/json'), 'X-Trace-ID': trace, ...(key ? { 'Idempotency-Key': key } : {}) },
      })
      requestId = upstream.headers.get('x-request-id') ?? undefined
      if (requestId && /^[A-Za-z0-9_.:-]{1,96}$/.test(requestId)) res.setHeader('X-Request-ID', requestId)
      const raw = await upstream.text()
      if (upstream.ok) {
        const value = JSON.parse(raw)
        if (!requestId || (operation.response_field && value[operation.response_field] !== operation.response_id)) return fail(502, 'acceptance_response_identity_invalid')
        if (operation.response_field === 'job_id') jobId = value.job_id
      }
      ok = upstream.ok;res.statusCode = upstream.status;res.setHeader('Content-Type', 'application/json');res.end(raw)
    } catch (error) {
      const code = error instanceof Error ? error.message : ''
      fail(403, /^acceptance_[a-z_]+$/.test(code) ? code : 'acceptance_stopped_preserve_original_record')
    }
  }
  return { name: 'reviewed-asset-acceptance-guard', configureServer(server) { server.middlewares.use(middleware) } }
}
