import type { Plugin, Connect } from 'vite'
import { Readable, Transform } from 'node:stream'
import { randomUUID } from 'node:crypto'
import { mkdir, appendFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { requestLog } from './readonly-proxy.ts'

export function assetRoute(path: string, method: string) {
  if (/^\/api\/vendor-cloud\/v2\/imports\/import-[a-f0-9]{32}\/processing-target$/.test(path)) return method === 'GET' || method === 'POST'
  if (path === '/api/vendor-cloud/v2/imports') return method === 'GET' || method === 'POST'
  if (/^\/api\/vendor-cloud\/v2\/(?:options|scenes\/[A-Za-z0-9_-]{1,96}|imports\/import-[a-f0-9]{32}|submissions\/[a-f0-9]{64})$/.test(path)) return method === 'GET'
  if (path === '/api/vendor-cloud/imports') return method === 'POST'
  if (/^\/api\/vendor-cloud\/(?:options|scenes\/page\/(?:[1-9][0-9]{0,3}|10000)|scenes\/[A-Za-z0-9_-]{1,96}|imports\/import-[a-f0-9]{32})$/.test(path)) return method === 'GET'
  if (path === '/api/model-assets') return ['GET', 'POST'].includes(method)
  if (path === '/api/model-assets/options') return method === 'GET'
  if (
    /^\/api\/model-assets\/asset-[a-f0-9]{32}\/scene-builds(?:\/build-[a-f0-9]{32}(?:\/report|\/files\/scene\.(?:blend|glb))?)?$/.test(
      path,
    )
  )
    return (
      method === 'GET' ||
      (method === 'HEAD' && /\/files\/scene\.glb$/.test(path)) ||
      (method === 'POST' && path.endsWith('/scene-builds'))
    )
  if (/^\/api\/model-assets\/asset-[a-f0-9]{32}\/spatial-points$/.test(path))
    return method === 'GET'
  if (
    /^\/api\/model-assets\/asset-[a-f0-9]{32}\/spatial-versions\/spatial-[a-f0-9]{32}\/reviews(?:\/review-[a-f0-9]{32})?$/.test(
      path,
    )
  )
    return method === 'GET' || (method === 'POST' && path.endsWith('/reviews'))
  if (
    /^\/api\/model-assets\/asset-[a-f0-9]{32}\/spatial-versions(?:\/spatial-[a-f0-9]{32}(?:\/files\/[A-Za-z0-9%_.\-/]+)?)?$/.test(
      path,
    )
  )
    return method === 'GET' || (method === 'POST' && path.endsWith('/spatial-versions'))
  if (/^\/api\/model-assets\/asset-[a-f0-9]{32}\/spatial-preview$/.test(path))
    return method === 'POST'
  return (
    /^\/api\/model-assets\/asset-[a-f0-9]{32}(?:\/content|\/files\/[A-Za-z0-9%_.\-/]+)?$/.test(
      path,
    ) &&
    (['GET', 'HEAD'].includes(method) ||
      (method === 'DELETE' && !path.endsWith('/content') && !path.includes('/files/')) ||
      (method === 'PUT' && path.endsWith('/content')))
  )
}
export function modelAssetProxy(env: Record<string, string>): Plugin {
  const middleware: Connect.NextHandleFunction = async (req, res, next) => {
    const url = new URL(req.url ?? '/', 'http://localhost')
    if (!url.pathname.startsWith('/api/model-assets') && !url.pathname.startsWith('/api/vendor-cloud')) return next()
    const trace = randomUUID(),
      started = performance.now(),
      method = req.method ?? 'GET'
    let ok = false,
      requestId: string | undefined
    res.setHeader('X-Trace-ID', trace)
    res.setHeader('Cache-Control', 'no-store')
    res.on('finish', () => {
      const operation = url.pathname.startsWith('/api/vendor-cloud') ? 'frontend.vendor_cloud'
        : url.pathname.includes('/scene-builds')
        ? 'frontend.scene_build'
        : url.pathname.includes('/spatial-')
          ? 'frontend.spatial_operation'
          : method === 'DELETE'
            ? 'frontend.asset_delete'
            : ['POST', 'PUT'].includes(method)
              ? 'frontend.asset_upload'
              : 'frontend.asset_read'
      const directory = resolve('..', 'data', 'logs', 'operations')
      void mkdir(directory, { recursive: true })
        .then(() =>
          appendFile(
            resolve(directory, `assets-${process.pid}.jsonl`),
            JSON.stringify(
              requestLog(
                trace,
                ok,
                performance.now() - started,
                method,
                requestId,
                undefined,
                operation,
              ),
            ) + '\n',
          ),
        )
        .catch(() => {})
    })
    const fail = (status: number, code: string) => {
      res.statusCode = status
      res.setHeader('Content-Type', 'application/json')
      res.end(JSON.stringify({ detail: { code }, trace_id: trace }))
    }
    if (process.env.ROOM_READONLY_DISABLED === '1' || !env.ROOM_API_TARGET)
      return fail(503, 'asset_service_not_configured')
    if (
      !/^(localhost|127\.0\.0\.1)(:\d+)?$/.test(req.headers.host ?? '') ||
      !assetRoute(url.pathname, method) ||
      url.search ||
      /%2f|%5c|%2e|\.\./i.test(url.pathname)
    )
      return fail(403, 'asset_route_rejected')
    const writing = ['POST', 'PUT', 'DELETE'].includes(method)
    if (writing && req.headers.origin !== `http://${req.headers.host}`)
      return fail(403, 'origin_rejected')
    if (
      writing &&
      env[
        url.pathname.endsWith('/processing-target')
          ? 'ROOM_PROCESSING_REGISTER_ENABLED'
          : url.pathname.startsWith('/api/vendor-cloud')
          ? 'ROOM_CLOUD_IMPORT_ENABLED'
          : url.pathname.includes('/scene-builds')
          ? 'ROOM_SCENE_BUILD_ENABLED'
          : url.pathname.includes('/spatial-')
            ? 'ROOM_SPATIAL_PROCESS_ENABLED'
            : method === 'DELETE'
              ? 'ROOM_ASSET_DELETE_ENABLED'
              : 'ROOM_ASSET_UPLOAD_ENABLED'
      ] !== '1'
    )
      return fail(403, 'asset_write_not_enabled')
    const headers: Record<string, string> = { 'X-Trace-ID': trace }
    if (req.headers['content-type']) headers['Content-Type'] = req.headers['content-type']
    if (typeof req.headers['idempotency-key'] === 'string')
      headers['Idempotency-Key'] = req.headers['idempotency-key']
    try {
      let body: ReadableStream | undefined
      if (writing) {
        let bytes = 0
        const maximum = method === 'PUT' ? 256 * 1024 ** 2 : 4096
        const limiter = new Transform({
          transform(chunk, _encoding, callback) {
            bytes += chunk.length
            callback(bytes > maximum ? Error('asset_payload_limit') : null, chunk)
          },
        })
        body = Readable.toWeb(req.pipe(limiter)) as ReadableStream
      }
      const init: RequestInit & { duplex?: 'half' } = {
        method,
        headers,
        redirect: 'error',
        signal: AbortSignal.timeout(
          writing || url.pathname.endsWith('/content') || url.pathname.includes('/files/')
            ? 300000
            : 15000,
        ),
        ...(body ? { body, duplex: 'half' as const } : {}),
      }
      const upstream = await fetch(new URL(url.pathname, env.ROOM_API_TARGET), init)
      requestId = upstream.headers.get('x-request-id') ?? undefined
      if (requestId && /^[A-Za-z0-9_.:-]{1,96}$/.test(requestId))
        res.setHeader('X-Request-ID', requestId)
      if (!upstream.ok) {
        const error = (await upstream.json().catch(() => ({}))) as { detail?: { code?: string } }
        return fail(
          upstream.status,
          /^[a-z_]{1,96}$/.test(error.detail?.code ?? '')
            ? error.detail!.code!
            : 'asset_request_failed',
        )
      }
      if (method === 'GET' && url.pathname.endsWith('/processing-target')) {
        const result = await upstream.json() as Record<string, unknown>
        res.setHeader('Content-Type', 'application/json'); ok = true
        return res.end(JSON.stringify({ ...result, registration_enabled: result.registration_enabled === true && env.ROOM_PROCESSING_REGISTER_ENABLED === '1' }))
      }
      if (url.pathname === '/api/vendor-cloud/options') {
        const options = await upstream.json() as Record<string, unknown>
        res.setHeader('Content-Type', 'application/json'); ok = true
        return res.end(JSON.stringify({ ...options, import_enabled: options.import_enabled === true && env.ROOM_CLOUD_IMPORT_ENABLED === '1' }))
      }
      if (url.pathname === '/api/model-assets/options') {
        const options = (await upstream.json()) as Record<string, unknown>
        res.setHeader('Content-Type', 'application/json')
        ok = true
        return res.end(
          JSON.stringify({
            ...options,
            scene_build:
              options.scene_build && typeof options.scene_build === 'object'
                ? {
                    ...options.scene_build,
                    submission_enabled:
                      (options.scene_build as Record<string, unknown>).submission_enabled ===
                        true && env.ROOM_SCENE_BUILD_ENABLED === '1',
                  }
                : { api_available: false, submission_enabled: false },
            cpu_obj_processing_enabled:
              options.cpu_obj_processing_enabled === true &&
              env.ROOM_SPATIAL_PROCESS_ENABLED === '1',
            upload_enabled:
              options.upload_enabled === true && env.ROOM_ASSET_UPLOAD_ENABLED === '1',
            delete_enabled:
              options.delete_enabled === true && env.ROOM_ASSET_DELETE_ENABLED === '1',
          }),
        )
      }
      res.statusCode = upstream.status
      for (const name of [
        'content-type',
        'content-length',
        'content-disposition',
        'x-asset-sha256',
        'x-content-type-options',
      ]) {
        const value = upstream.headers.get(name)
        if (value) res.setHeader(name, value)
      }
      ok = true
      if (method === 'HEAD' || !upstream.body) res.end()
      else
        Readable.fromWeb(upstream.body as never)
          .on('error', () => res.destroy())
          .pipe(res)
    } catch {
      fail(502, 'asset_connection_failed_check_original_id')
    }
  }
  return {
    name: 'burnscape-model-assets',
    configureServer(server) {
      server.middlewares.use(middleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use(middleware)
    },
  }
}
