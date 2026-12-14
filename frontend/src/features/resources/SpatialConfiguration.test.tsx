import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react'
import { SpatialConfiguration } from './SpatialConfiguration'
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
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
  expect(screen.getByRole('link', { name: 'derived.zip' }).getAttribute('href')).toContain(
    '/spatial-versions/spatial-',
  )
  await waitFor(() => expect(storage.size).toBe(0))
  fireEvent.change(screen.getByLabelText('新资产边界JSON'), {
    target: { value: '[[0,0],[2,0],[0,2]]' },
  })
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
})
