import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Context, empty } from './context'
import { ModelAssetLibrary } from './ModelAssetLibrary'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })
function open(configured = true) {
  render(<MemoryRouter><Context.Provider value={{ ...empty, modelAssetsConfigured: configured }}><ModelAssetLibrary /></Context.Provider></MemoryRouter>)
}
it('真实能力读取成功但窗口关闭时不误报接口未部署，不发送写请求', async () => {
  const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
    expect(init?.method ?? 'GET').toBe('GET')
    return new Response(JSON.stringify(path.endsWith('/options')
      ? { upload_enabled: false, delete_enabled: false } : { assets: [] }))
  })
  vi.stubGlobal('fetch', fetcher)
  open()
  expect(await screen.findByText('资产接口已连接；当前上传窗口关闭，仅可查询已有资产。')).toBeTruthy()
  expect((screen.getByLabelText('选择扫描ZIP或GLB') as HTMLInputElement).disabled).toBe(true)
  expect(await screen.findByText(/尚无上传资产/)).toBeTruthy()
  expect(fetcher).toHaveBeenCalledTimes(2)
})
it('接口读取失败与窗口关闭分别提示', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: { code: 'asset_api_not_deployed' } }), { status: 404 })))
  open()
  expect(await screen.findByText('资产能力读取失败。请刷新上传资产，具体原因见下方错误。')).toBeTruthy()
  expect(screen.queryByText(/当前上传窗口关闭/)).toBeNull()
  expect(screen.getByRole('alert').textContent).toContain('尚未部署')
})
it('未连接时给出连接前置条件且不请求接口', () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  open(false)
  expect(screen.getByText('资产服务尚未连接。请先检查页面顶部连接状态。')).toBeTruthy()
  expect(fetcher).not.toHaveBeenCalled()
})
