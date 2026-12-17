import { expect, it, vi, afterEach } from 'vitest'
import { mkdtemp, rm, readFile, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve, dirname, basename } from 'node:path'
import { createHash } from 'node:crypto'
import { validateWrite, claimOperation, assertOpenWindow, assetAcceptanceGuard, type AcceptanceScope } from '../../../local/asset-acceptance-guard'
import { Readable, Writable } from 'node:stream'
import type { IncomingMessage, ServerResponse } from 'node:http'

afterEach(() => vi.unstubAllGlobals())

function scope(): AcceptanceScope {
  return { window_id: 'reviewed', origin: 'http://127.0.0.1:5183', api_target: 'http://172.25.76.201:8000', expires_after_seconds: 3600,
    ledger_directory: 'private', window_receipt: 'receipt', disabled_file: 'disabled', operations: [
      { id: 'scan_reserve', method: 'POST', path: '/api/model-assets', key: 'reviewed-key', json: { sha256: 'a'.repeat(64), kind: 'scan_zip' } },
      { id: 'scan_upload', method: 'PUT', path: '/api/model-assets/asset-a/content', bytes_sha256: createHash('sha256').update('fixed').digest('hex'), size_bytes: 5 },
      { id: 'glb_delete', method: 'DELETE', path: '/api/model-assets/asset-g', json: { confirm_delete: true } },
    ] }
}
it('固定原键和JSON正文绑定，拒绝任意渲染/额外资产或变更参数', () => {
  const s = scope(), body = Buffer.from(JSON.stringify({ kind: 'scan_zip', sha256: 'a'.repeat(64) }))
  expect(validateWrite(s, 'POST', '/api/model-assets', 'reviewed-key', body).id).toBe('scan_reserve')
  for (const [method, path, key, raw] of [
    ['POST', '/api/room-jobs', 'reviewed-key', body], ['POST', '/api/model-assets', 'different-key', body],
    ['DELETE', '/api/model-assets/asset-original', undefined, Buffer.from('{"confirm_delete":true}')],
    ['POST', '/api/model-assets', 'reviewed-key', Buffer.from('{"kind":"preview_glb"}')],
  ] as const) expect(() => validateWrite(s, method, path, key, raw)).toThrow()
})
it('上传大小及SHA必须匹配固定字节', () => {
  expect(validateWrite(scope(), 'PUT', '/api/model-assets/asset-a/content', undefined, Buffer.from('fixed')).id).toBe('scan_upload')
  expect(() => validateWrite(scope(), 'PUT', '/api/model-assets/asset-a/content', undefined, Buffer.from('other'))).toThrow('acceptance_input_changed')
})
it('操作在请求前占用一次额度，重启后也不能再次发送，记录不含原键或正文', async () => {
  const folder = await mkdtemp(join(tmpdir(), 'asset-window-ledger-'))
  if (dirname(resolve(folder)) !== resolve(tmpdir()) || !basename(folder).startsWith('asset-window-ledger-')) throw Error('Unexpected test cleanup path')
  try {
    const operation = scope().operations[0]
    await claimOperation(folder, operation)
    await expect(claimOperation(folder, operation)).rejects.toThrow()
    const raw = await readFile(join(folder, 'scan_reserve.json'), 'utf8')
    expect(raw).not.toContain('reviewed-key')
    expect(raw).not.toContain('sha256')
  } finally {
    await rm(folder, { recursive: true })
  }
})
it('没有成功开启回执、计划不符或过期时禁止专用入口写入', () => {
  const receipt = { window_configured: true, mode: 'open', window_id: 'reviewed', plan_sha256: 'plan', opened_at_epoch: 100 }
  expect(() => assertOpenWindow(scope(), receipt, 'plan', 110000)).not.toThrow()
  expect(() => assertOpenWindow(scope(), { ...receipt, mode: 'close' }, 'plan', 110000)).toThrow()
  expect(() => assertOpenWindow(scope(), receipt, 'other', 110000)).toThrow()
  expect(() => assertOpenWindow(scope(), receipt, 'plan', 3701000)).toThrow()
})

it('实际中间件只转发固定字节及白名单头，未知结果消耗额度且不可重发', async () => {
  const folder = await mkdtemp(join(tmpdir(), 'asset-window-ledger-'))
  if (dirname(resolve(folder)) !== resolve(tmpdir()) || !basename(folder).startsWith('asset-window-ledger-')) throw Error('Unexpected cleanup path')
  try {
    const s = scope()
    Object.assign(s, { ledger_directory: join(folder, 'ledger'), window_receipt: join(folder, 'open.json'), disabled_file: join(folder, 'disabled.json') })
    while (s.operations.length < 9) s.operations.push({ id: 'unused', method: 'POST', path: '/not-used', json: {} })
    await writeFile(s.window_receipt, JSON.stringify({ window_configured: true, mode: 'open', window_id: 'reviewed', plan_sha256: 'plan', opened_at_epoch: Date.now() / 1000 }))
    let middleware!: (req: IncomingMessage, res: ServerResponse, next: () => void) => Promise<void>
    const configure = assetAcceptanceGuard(s, 'plan').configureServer as (server: unknown) => void
    configure({ middlewares: { use(fn: typeof middleware) { middleware = fn } } })
    const fetcher = vi.fn(async (_url: URL, init: RequestInit) => {
      expect(init.headers).not.toHaveProperty('Authorization')
      expect(init.headers).not.toHaveProperty('cookie')
      expect(Buffer.from(init.body as Buffer).toString()).toBe('fixed')
      throw Error('private upstream detail')
    })
    vi.stubGlobal('fetch', fetcher)
    async function request(origin = s.origin) {
      const req = Object.assign(Readable.from([Buffer.from('fixed')]), { method: 'PUT', url: '/api/model-assets/asset-a/content',
        setTimeout: () => {}, headers: { host: '127.0.0.1:5183', origin, authorization: 'private', cookie: 'private', 'content-type': 'model/gltf-binary' } })
      const chunks: Buffer[] = [], headers: Record<string, unknown> = {}
      const res = Object.assign(new Writable({ write(chunk, _encoding, done) { chunks.push(Buffer.from(chunk));done() } }), { statusCode: 200, setHeader(name: string, value: unknown) { headers[name] = value } })
      await middleware(req as unknown as IncomingMessage, res as unknown as ServerResponse, () => { throw Error('Write must not fall through') })
      await vi.waitFor(() => expect(res.writableFinished).toBe(true))
      return { status: res.statusCode, body: Buffer.concat(chunks).toString(), headers }
    }
    expect((await request('http://untrusted.invalid')).status).toBe(403)
    expect(fetcher).not.toHaveBeenCalled()
    const first = await request()
    expect(first.status).toBe(403)
    expect(first.body).not.toContain('private upstream detail')
    expect(first.headers['X-Trace-ID']).toBeTruthy()
    expect((await request()).status).toBe(403)
    expect(fetcher).toHaveBeenCalledTimes(1)
    await writeFile(s.disabled_file, '{}')
    expect((await request()).body).toContain('acceptance_window_locally_closed')
  } finally { await rm(folder, { recursive: true }) }
})
