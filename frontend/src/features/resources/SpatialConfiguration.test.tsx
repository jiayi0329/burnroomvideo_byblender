import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react'
import { SpatialConfiguration } from './SpatialConfiguration'
import { recorder } from '@/lib/telemetry/operations'
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
it('自交边界只显示本地错误，不发送CPU请求；输入日志不携带坐标', async () => {
  const fetcher = vi.fn(async () => new Response('{"versions":[]}'))
  vi.stubGlobal('fetch', fetcher)
  const log = vi.spyOn(recorder, 'record')
  render(<SpatialConfiguration assetId={'asset-' + 'd'.repeat(32)} />)
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1))
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), { target: { value: '[[0,0],[2,2],[0,2],[2,0]]' } })
  fireEvent.click(screen.getByRole('checkbox'))
  const save = screen.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' }) as HTMLButtonElement
  expect(save.disabled).toBe(true)
  expect(screen.getByText(/边界存在交叉或接触/, { selector: '#boundary-feedback' })).toBeTruthy()
  fireEvent.click(save)
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(log).toHaveBeenCalledWith('draft_change', expect.any(Function))
  expect(log.mock.calls[0].length).toBe(2)
})
it('恢复结果未知的原边界保留原键，撤销确认且不自动保存', () => {
  const body = JSON.stringify({ polygon: [[-1, -1], [1, -1], [0, 1]], coordinate_basis: 'raw_obj_xy', units: 'metres', confirmed: true })
  const getItem = vi.fn(() => JSON.stringify({ key: 'original-key', body })), removeItem = vi.fn()
  Object.defineProperty(window, 'localStorage', { configurable: true, value: { getItem, removeItem } })
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{"versions":[]}')))
  render(<SpatialConfiguration assetId={'asset-' + 'd'.repeat(32)} processingEnabled={false} />)
  fireEvent.click(screen.getByRole('button', { name: '恢复待核对边界草稿' }))
  expect((screen.getByLabelText('新资产边界JSON') as HTMLTextAreaElement).value).toBe('[[-1,-1],[1,-1],[0,1]]')
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
  expect(removeItem).not.toHaveBeenCalled()
})
it('明确422拒绝后允许修正边界，不保留失败提交键', async () => {
  const storage = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => storage.set(k, v),
      removeItem: (k: string) => storage.delete(k),
    },
  })
  let posts = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') {
        posts++
        return posts === 1
          ? new Response(JSON.stringify({ detail: { code: 'invalid_spatial_polygon' } }), {
              status: 422,
            })
          : new Response('{}')
      }
      return new Response('{"versions":[]}')
    }),
  )
  render(<SpatialConfiguration assetId={'asset-' + 'd'.repeat(32)} />)
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), {
    target: { value: '[[0,0],[1,0],[0,1]]' },
  })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' }))
  await screen.findByText(/输入校验未通过/)
  expect(storage.size).toBe(0)
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), {
    target: { value: '[[0,0],[2,0],[0,2]]' },
  })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' }))
  await screen.findByText('独立空间版本与派生OBJ已保存，尚未审核，不可提交渲染。')
  expect(posts).toBe(2)
})
it('明确确认后保存独立版本、读取报告链接，修改边界撤销确认', async () => {
  const storage = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => storage.set(k, v),
      removeItem: (k: string) => storage.delete(k),
    },
  })
  let saved = false
  const fetcher = vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      saved = true
      expect(JSON.parse(init.body as string).confirmed).toBe(true)
      return new Response(JSON.stringify({ version: 'spatial-' + 'a'.repeat(32) }))
    }
    return new Response(
      JSON.stringify({
        versions: saved
          ? [
              {
                version: 'spatial-' + 'a'.repeat(32),
                triangle_count: 1,
                outputs: [{ path: 'derived.zip', sha256: 'b'.repeat(64) }],
              },
            ]
          : [],
      }),
    )
  })
  vi.stubGlobal('fetch', fetcher)
  render(<SpatialConfiguration assetId={'asset-' + 'c'.repeat(32)} />)
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), {
    target: { value: '[[0,0],[1,0],[0,1]]' },
  })
  const save = screen.getByRole('button', {
    name: '保存新空间版本并生成派生OBJ（CPU）',
  }) as HTMLButtonElement
  expect(save.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(save)
  await screen.findByRole('link', { name: '下载处理报告' })
  fireEvent.click(screen.getByText('派生文件与SHA（1）', { selector: 'summary' }))
  expect(screen.getByRole('link', { name: 'derived.zip' }).getAttribute('href')).toContain(
    '/spatial-versions/spatial-',
  )
  await waitFor(() => expect(storage.size).toBe(0))
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), {
    target: { value: '[[0,0],[2,0],[0,2]]' },
  })
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
})
