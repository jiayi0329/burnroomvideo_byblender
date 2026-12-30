import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react'
import { CloudImport } from './CloudImport'
import { assetRoute } from '../../../local/model-asset-proxy'
import { requestLog } from '../../../local/readonly-proxy'

beforeEach(() => {
  const values = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key), clear: () => values.clear() })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
it('服务恢复和最近记录刷新只重读接口，不提交导入', async () => {
  let connected = false
  const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
    expect(init?.method ?? 'GET').toBe('GET')
    if (path.endsWith('/options') && !connected) return new Response('{}', { status: 503 })
    return new Response(JSON.stringify(path.endsWith('/options') ? { schema_version: 2, read_enabled: true, import_enabled: false }
      : path.endsWith('/status') ? { cloud_import_enabled: false } : { imports: [] }))
  })
  vi.stubGlobal('fetch', fetcher)
  render(<CloudImport />)
  await screen.findByText('云端导入服务尚未就绪，请联系管理员。')
  connected = true
  fireEvent.click(screen.getByRole('button', { name: '重新连接导入服务' }))
  await waitFor(() => expect((screen.getByRole('button', { name: '刷新最近记录' }) as HTMLButtonElement).disabled).toBe(false))
  const count = () => fetcher.mock.calls.filter(([path]) => path.endsWith('/imports')).length
  await waitFor(() => expect(count()).toBe(1))
  fireEvent.click(screen.getByRole('button', { name: '刷新最近记录' }))
  await waitFor(() => expect(count()).toBe(2))
})
it('路由和日志只开放指定云端契约，不接收凭证路径', () => {
  expect(assetRoute('/api/vendor-cloud/v2/imports','GET')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/v2/imports','POST')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/v2/imports/import-'+'a'.repeat(32)+'/processing-target','POST')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/v2/imports/import-'+'a'.repeat(32)+'/processing-target','DELETE')).toBe(false)
  expect(assetRoute('/api/vendor-cloud/v2/submissions/'+'a'.repeat(64),'GET')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/v2/submissions/'+'a'.repeat(64),'POST')).toBe(false)
  expect(assetRoute('/api/vendor-cloud/v2/login','POST')).toBe(false)
  expect(assetRoute('/api/vendor-cloud/imports','POST')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/scenes/page/1','GET')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/scenes/page/10000','GET')).toBe(true)
  expect(assetRoute('/api/vendor-cloud/scenes/page/10001','GET')).toBe(false)
  expect(assetRoute('/api/vendor-cloud/login','POST')).toBe(false)
  expect(assetRoute('/api/vendor-cloud/imports/import-'+'a'.repeat(32),'DELETE')).toBe(false)
  const event = requestLog('trace',false,12,'POST','request',undefined,'frontend.vendor_cloud')
  expect(event.error_code).toBe('vendor_cloud_failed')
  expect(event.trace_id).toBe('trace');expect(event.request_id).toBe('request')
})
