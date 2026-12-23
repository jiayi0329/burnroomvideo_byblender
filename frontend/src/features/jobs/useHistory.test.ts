import { afterEach, expect, it, vi } from 'vitest'
import { act, renderHook, waitFor } from '@testing-library/react'
import { useHistory } from './useHistory'
afterEach(() => vi.unstubAllGlobals())
it('服务器分页，失败后重新加载同一页，切换场景从第一页读取', async () => {
  let fail = true
  const fetcher = vi.fn(async (path: string) => {
    const url = new URL(path, 'http://localhost'), scene = url.searchParams.get('scene_code'), offset = Number(url.searchParams.get('offset'))
    if (offset === 20 && fail) return new Response('{}', { status: 503 })
    return new Response(JSON.stringify({ jobs: [{ scene_code: scene, job_id: `job-${offset}`, runtime_state: 'failed' }], has_more: offset === 0 }))
  })
  vi.stubGlobal('fetch', fetcher)
  const view = renderHook(({ scene }) => useHistory(scene, [], true), { initialProps: { scene: 'scene-a' } })
  await waitFor(() => expect(view.result.current.items).toHaveLength(1))
  act(() => view.result.current.more())
  await waitFor(() => expect(view.result.current.error).toBeTruthy())
  expect(view.result.current.items).toHaveLength(1)
  fail = false
  act(() => view.result.current.more())
  await waitFor(() => expect(view.result.current.items).toHaveLength(2))
  expect(fetcher.mock.calls[2][0]).toContain('offset=20')
  view.rerender({ scene: 'scene-b' })
  await waitFor(() => expect(view.result.current.items[0]?.scene_code).toBe('scene-b'))
  expect(fetcher.mock.calls.at(-1)![0]).toContain('offset=0')
})
it('拒绝混入其他场景的任务', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ jobs: [{ scene_code: 'other', job_id: 'other-job', runtime_state: 'failed' }], has_more: false }))))
  const view = renderHook(() => useHistory('scene-a', [], true))
  await waitFor(() => expect(view.result.current.error).toBeTruthy())
  expect(view.result.current.items).toEqual([])
})
