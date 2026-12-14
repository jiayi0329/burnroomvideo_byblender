import { expect, it, vi, afterEach } from 'vitest'
import { Readable, Writable } from 'node:stream'
import type { IncomingMessage, ServerResponse } from 'node:http'
import { modelAssetProxy } from '../../../local/model-asset-proxy'

afterEach(() => vi.unstubAllGlobals())
function handler(env: Record<string, string>) {
  let middleware!: (req: IncomingMessage, res: ServerResponse, next: () => void) => Promise<void>
  const configure = modelAssetProxy(env).configureServer as (server: unknown) => void
  configure({
    middlewares: {
      use(fn: typeof middleware) {
        middleware = fn
      },
    },
  })
  return middleware
}
async function request(env: Record<string, string>, origin = 'http://127.0.0.1:5173') {
  const req = Object.assign(Readable.from([Buffer.from('asset-body')]), {
    method: 'PUT',
    url: `/api/model-assets/asset-${'a'.repeat(32)}/content`,
    headers: {
      host: '127.0.0.1:5173',
      origin,
      'content-type': 'model/gltf-binary',
      cookie: 'private-cookie',
      authorization: 'private-credential',
    },
  })
  const chunks: Buffer[] = [],
    headers: Record<string, unknown> = {}
  const res = Object.assign(
    new Writable({
      write(chunk, _encoding, done) {
        chunks.push(Buffer.from(chunk))
        done()
      },
    }),
    {
      statusCode: 200,
      setHeader(k: string, v: unknown) {
        headers[k] = v
      },
    },
  )
  await handler(env)(req as unknown as IncomingMessage, res as unknown as ServerResponse, () => {})
  await vi.waitFor(() => expect(res.writableFinished).toBe(true))
  return { status: res.statusCode, data: JSON.parse(Buffer.concat(chunks).toString()), headers }
}
it('上传开关和同源检查失败时不发送上游请求', async () => {
  const fetcher = vi.fn()
  vi.stubGlobal('fetch', fetcher)
  expect((await request({ ROOM_API_TARGET: 'http://fixture.invalid' })).status).toBe(403)
  expect(
    (
      await request(
        { ROOM_API_TARGET: 'http://fixture.invalid', ROOM_ASSET_UPLOAD_ENABLED: '1' },
        'http://untrusted.invalid',
      )
    ).status,
  ).toBe(403)
  expect(fetcher).not.toHaveBeenCalled()
})
it('仅将原始上传流及白名单头转发到固定资产路径，保留真实request_id', async () => {
  const fetcher = vi.fn(async (url: URL, init: RequestInit) => {
    expect(url.pathname).toBe(`/api/model-assets/asset-${'a'.repeat(32)}/content`)
    expect(init.headers).not.toHaveProperty('cookie')
    expect(init.headers).not.toHaveProperty('authorization')
    expect(await new Response(init.body).text()).toBe('asset-body')
    return new Response(JSON.stringify({ status: 'preview_only' }), {
      headers: { 'Content-Type': 'application/json', 'X-Request-ID': 'asset-test-request' },
    })
  })
  vi.stubGlobal('fetch', fetcher)
  const response = await request({
    ROOM_API_TARGET: 'http://fixture.invalid',
    ROOM_ASSET_UPLOAD_ENABLED: '1',
  })
  expect(response.status).toBe(200)
  expect(response.data.status).toBe('preview_only')
  expect(response.headers['X-Request-ID']).toBe('asset-test-request')
  expect(fetcher).toHaveBeenCalledOnce()
})
