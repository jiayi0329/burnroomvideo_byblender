import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ProcessingTarget } from './ProcessingTarget'
const id = 'import-' + 'a'.repeat(32), version = 'scan-' + 'b'.repeat(32)
beforeEach(() => {
  const values = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key), clear: () => values.clear() })
})
afterEach(() => { cleanup(); localStorage.clear(); vi.unstubAllGlobals() })
it('未登记时明确阻塞，不伪造可处理链接', async () => {
  const fetcher = vi.fn(async () => new Response(JSON.stringify({ import_id: id, version_id: version, state: 'registration_required', asset_id: null, creates_asset: false, render_enabled: false })))
  vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  await screen.findByText(/扫描文件已导入，但尚未登记/)
  expect(screen.queryByRole('link')).toBeNull()
  expect(fetcher).toHaveBeenCalledTimes(1)
})
it('版本错配时拒绝打开任何资产', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ import_id: id, version_id: 'scan-' + 'c'.repeat(32), state: 'ready', asset_id: 'asset-' + 'd'.repeat(32), creates_asset: false, render_enabled: false }))))
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  await screen.findByRole('alert')
  expect(screen.queryByRole('link')).toBeNull()
})

it('明确确认后只登记一次，成功后GET核对并提供处理入口', async () => {
  const sha = 'c'.repeat(64), asset = 'asset-' + 'd'.repeat(32)
  let done = false
  const fetcher = vi.fn(async (_path: string, init?: RequestInit) => {
    if (init?.method === 'POST') {
      done = true
      return new Response(JSON.stringify({ import_id: id, version_id: version, manifest_sha256: sha, asset_id: asset, state: 'ready', creates_render_task: false, render_enabled: false }))
    }
    return new Response(JSON.stringify({ import_id: id, version_id: version, manifest_sha256: sha, state: done ? 'ready' : 'registration_required', asset_id: done ? asset : null, creates_asset: false, render_enabled: false, registration_enabled: true }))
  })
  vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  const confirm = await screen.findByLabelText('确认将此导入版本登记为可处理资产')
  expect((screen.getByRole('button', { name: '确认登记处理资产' }) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(confirm)
  fireEvent.click(screen.getByRole('button', { name: '确认登记处理资产' }))
  await screen.findByRole('link', { name: '打开该资产的空间配置' })
  expect(fetcher.mock.calls.filter(call => call[1]?.method === 'POST')).toHaveLength(1)
  expect(localStorage.getItem(`burnscape.processing.registration.${id}`)).toBeNull()
  expect(localStorage.getItem(`burnscape.processing.registration.${id}.completed`)).not.toBeNull()
})

it('POST响应丢失后保留原请求，GET未完成时不允许重复提交', async () => {
  const fetcher = vi.fn(async (_path: string, init?: RequestInit) => {
    if (init?.method === 'POST') throw Error('disconnected')
    return new Response(JSON.stringify({ import_id: id, version_id: version, manifest_sha256: 'c'.repeat(64), state: 'registration_required', asset_id: null, creates_asset: false, render_enabled: false, registration_enabled: true }))
  })
  vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  fireEvent.click(await screen.findByLabelText('确认将此导入版本登记为可处理资产'))
  fireEvent.click(screen.getByRole('button', { name: '确认登记处理资产' }))
  await screen.findByRole('alert')
  const original = localStorage.getItem(`burnscape.processing.registration.${id}`)
  expect(original).not.toBeNull()
  fireEvent.click(screen.getByRole('button', { name: '核对处理资产' }))
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  expect((screen.getByRole('button', { name: '确认登记处理资产' }) as HTMLButtonElement).disabled).toBe(true)
  expect(localStorage.getItem(`burnscape.processing.registration.${id}`)).toBe(original)
  expect(fetcher.mock.calls.filter(call => call[1]?.method === 'POST')).toHaveLength(1)
})
