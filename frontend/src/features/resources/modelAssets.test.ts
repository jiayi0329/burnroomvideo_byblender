import { afterEach, expect, it, vi } from 'vitest'
import { assetUrl, uploadReservation, clearUploadReservation } from './modelAssets'
import { assetRoute } from '../../../local/model-asset-proxy'
import { requestLog } from '../../../local/readonly-proxy'
import { webcrypto } from 'node:crypto'

afterEach(() => vi.unstubAllGlobals())
it('新资产路由不接收旧Room8路径、任意URL、跨资产文件或渲染入口', () => {
  const id = 'asset-' + 'a'.repeat(32)
  expect(assetUrl(id, 'model/mesh.obj')).toBe(`/api/model-assets/${id}/files/model/mesh.obj`)
  expect(() => assetUrl('Room8')).toThrow()
  expect(() => assetUrl(id, '../room.blend')).toThrow()
  expect(assetRoute(`/api/model-assets/${id}/content`, 'PUT')).toBe(true)
  expect(assetRoute(`/api/model-assets/${id}/files/mesh.obj`, 'DELETE')).toBe(false)
  expect(assetRoute('/api/render', 'POST')).toBe(false)
  expect(assetRoute(`/api/model-assets/${id}/render`, 'POST')).toBe(false)
  const build = `/api/model-assets/${id}/scene-builds/build-${'b'.repeat(32)}`
  expect(assetRoute(`/api/model-assets/${id}/scene-builds`, 'POST')).toBe(true)
  expect(assetRoute(`${build}/files/scene.glb`, 'HEAD')).toBe(true)
  expect(assetRoute(`${build}/files/blender.log`, 'GET')).toBe(false)
  expect(assetRoute(`${build}/files/scene.glb`, 'POST')).toBe(false)
})
it('未知上传结果保留原键和元数据，禁止换文件后新建请求', async () => {
  vi.stubGlobal('crypto', webcrypto)
  const map = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => map.get(k) ?? null,
      setItem: (k: string, v: string) => map.set(k, v),
      removeItem: (k: string) => map.delete(k),
    },
  })
  const p = {
    filename: 'scan.zip',
    kind: 'scan_zip' as const,
    size_bytes: 100,
    sha256: 'a'.repeat(64),
  }
  const first = await uploadReservation(p),
    second = await uploadReservation(p)
  expect(second).toEqual(first)
  await expect(uploadReservation({ ...p, filename: 'other.zip' })).rejects.toThrow()
  clearUploadReservation('asset-' + 'b'.repeat(32))
  expect(map.size).toBe(1)
  clearUploadReservation(first.asset_id)
  expect(map.size).toBe(0)
})
it('代理上传与删除日志使用独立操作、真实追踪和失败码，不包含文件或原键', () => {
  const record = requestLog(
    'trace',
    false,
    12,
    'PUT',
    'request',
    undefined,
    'frontend.asset_upload',
  )
  expect(record).toMatchObject({
    operation: 'frontend.asset_upload',
    trace_id: 'trace',
    request_id: 'request',
    event: 'failure',
    error_code: 'asset_request_failed',
  })
  expect(record).not.toHaveProperty('filename')
  expect(record).not.toHaveProperty('idempotency_key')
})
