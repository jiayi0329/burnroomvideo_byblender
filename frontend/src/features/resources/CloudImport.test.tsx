import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { CloudImport } from './CloudImport'
import { assetRoute } from '../../../local/model-asset-proxy'
import { requestLog } from '../../../local/readonly-proxy'

beforeEach(() => {
  const values = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key), clear: () => values.clear() })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
const slot = 'burnscape.vendor-cloud.pending.v1'
function setup(fail = false) {
  const calls: { url: string; method: string }[] = []
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? 'GET' })
    const value = url.endsWith('/options') ? { credential_configured: true, read_enabled: true, import_enabled: true }
      : url.includes('/scenes/page/') ? { scenes: [{ scene_code: 'NEW-SCAN', name: '新扫描' }] }
        : url.includes('/scenes/') ? { scene_code: 'NEW-SCAN', files: ['mesh.obj','mesh.mtl','texture.jpg'], point_count: 4 }
          : { import_id: 'import-'+'a'.repeat(32), scene_code: 'NEW-SCAN', outcome: 'completed', asset_id: 'asset-'+'b'.repeat(32) }
    if (fail && init?.method === 'POST') throw Error('offline connection lost')
    return new Response(JSON.stringify(value), { headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fetch)
  render(<MemoryRouter><CloudImport /></MemoryRouter>)
  return calls
}

it('查询与选择场景后必须预检和确认，成功链接到独立资产', async () => {
  const calls = setup()
  await screen.findByText('云端查询已就绪。')
  fireEvent.click(screen.getByText('查询云端场景'))
  fireEvent.click(await screen.findByText('新扫描 · NEW-SCAN'))
  const submit = screen.getByText('确认云端导入') as HTMLButtonElement
  expect(submit.disabled).toBe(true)
  fireEvent.click(screen.getByText('核对云端模型与点位'))
  await screen.findByText(/点位 4 个/)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(submit)
  const link = await screen.findByText('进入该扫描资产空间配置')
  expect(link.getAttribute('href')).toBe('/processing?asset=asset-'+'b'.repeat(32))
  expect(calls.filter(c => c.method === 'POST')).toHaveLength(1)
  expect(JSON.parse(localStorage.getItem(slot)!).key).toBeTruthy()
})

it('连接失败保留原记录，只能查询，不能换键重发', async () => {
  const calls = setup(true)
  await screen.findByText('云端查询已就绪。')
  fireEvent.change(screen.getByLabelText('厂商场景码 sceneCode'),{ target: { value: 'NEW-SCAN' } })
  fireEvent.click(screen.getByText('核对云端模型与点位'))
  await screen.findByText(/点位 4 个/)
  fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认云端导入'))
  await screen.findByText(/连接或本地记录异常/)
  const original = localStorage.getItem(slot)
  expect(original).toBeTruthy()
  expect((screen.getByText('确认云端导入') as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByText('查询原云端导入'))
  await screen.findByText('已查询原导入记录，没有重新下载或创建资产。')
  expect(calls.filter(c => c.method === 'POST')).toHaveLength(1)
  expect(localStorage.getItem(slot)).toBe(original)
})

it('旧请求刷新后只查询，不自动导入', async () => {
  localStorage.setItem(slot,JSON.stringify({ import_id: 'import-'+'a'.repeat(32), key: 'original' }))
  const calls = setup()
  await screen.findByText('云端查询已就绪。')
  fireEvent.click(screen.getByText('查询原云端导入'))
  await screen.findByText('进入该扫描资产空间配置')
  expect(calls.every(c => c.method === 'GET')).toBe(true)
})

it('完成请求经后端复核后保留到历史，才允许准备下一次，不丢原键', async () => {
  const old = JSON.stringify({ import_id: 'import-'+'a'.repeat(32), key: 'original' })
  localStorage.setItem(slot,old)
  const calls = setup()
  await screen.findByText('云端查询已就绪。')
  fireEvent.click(screen.getByText('查询原云端导入'))
  fireEvent.click(await screen.findByText('保留完成记录并准备下一次导入'))
  await screen.findByText('已保留原完成请求，可选择另一场景；没有自动导入。')
  expect(localStorage.getItem(slot)).toBeNull()
  expect(localStorage.getItem(slot+'.history.import-'+'a'.repeat(32))).toBe(old)
  expect(calls.every(c => c.method === 'GET')).toBe(true)
})

it('路由和日志只开放指定云端契约，不接收凭证路径', () => {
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
