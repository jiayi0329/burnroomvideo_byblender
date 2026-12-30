import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Context, empty } from '@/features/resources/context'
import { ResultsPage } from './ResultsPage'
import { recorder } from '@/lib/telemetry/operations'
import * as submission from '@/features/jobs/submission'
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })
it('仅显示最近三条，不删除历史，不提供加载更多', () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })))
  const jobs = Array.from({ length: 5 }, (_, i) => ({ scene_code: 'TEST', room_id: `Room${i}`, job_id: `2026122${i}T010000Z_a`, runtime_state: 'failed' }))
  render(<MemoryRouter><Context.Provider value={{ ...empty, jobs }}><ResultsPage /></Context.Provider></MemoryRouter>)
  const list = within(screen.getByRole('complementary', { name: '视频任务列表' }))
  expect(list.getAllByRole('button', { name: /失败/ })).toHaveLength(3)
  expect(list.queryByText('TEST / Room0')).toBeNull()
  expect(jobs).toHaveLength(5)
  expect(screen.queryByRole('button', { name: '加载更多' })).toBeNull()
})
it('任务编号折叠，筛选只改变列表，失败任务没有重试或伪造进度', async () => {
  const fetcher = vi.fn(async (_path: string, _init?: RequestInit) => new Response('{}', { status: 503 }))
  vi.stubGlobal('fetch', fetcher)
  const record = vi.spyOn(recorder, 'record')
  render(<MemoryRouter><Context.Provider value={{ ...empty, jobs: [
    { scene_code: 'TEST', room_id: 'Room8', job_id: '20261223T010000Z_b', runtime_state: 'failed', error_code: 'render_failed' },
    { scene_code: 'TEST', room_id: 'Room8', job_id: '20261222T010000Z_a', runtime_state: 'preparing' },
  ] }}><ResultsPage /></Context.Provider></MemoryRouter>)
  const list = screen.getByRole('complementary', { name: '视频任务列表' })
  expect(within(list).queryByText('20261223T010000Z_b')).toBeNull()
  expect(screen.getByText('错误详情与更多信息', { selector: 'summary' }).parentElement?.hasAttribute('open')).toBe(false)
  expect(screen.queryByRole('progressbar')).toBeNull()
  fireEvent.change(screen.getByLabelText('任务状态'), { target: { value: 'active' } })
  expect(within(list).queryByText('失败')).toBeNull()
  expect(within(list).getByText('正在准备')).toBeTruthy()
  expect(record).toHaveBeenCalledWith('resource_select', expect.any(Function))
  expect(screen.queryByRole('button', { name: /重试|暂停|取消/ })).toBeNull()
  expect(fetcher.mock.calls.every(c => !(c[1] as RequestInit | undefined)?.method || (c[1] as RequestInit)?.method === 'GET')).toBe(true)
})

it('默认最新任务，浏览器保存的旧提交不覆盖默认选择且不被清除', async () => {
  const old = '20261222T010000Z_old', latest = '20261223T010000Z_new'
  vi.spyOn(submission, 'restoreSubmission').mockReturnValue({ key: 'original-pending-key', job_id: old,
    payload: submission.v15Payload({ scene_code: 'TEST', room_id: 'Room8', asset_version: 'asset-v1', layout_version_id: 1 }) })
  const fetcher = vi.fn(async (_path: string) => new Response('{}', { status: 503 }))
  vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><Context.Provider value={{ ...empty, jobs: [
    { scene_code: 'TEST', room_id: 'Room8', job_id: old, runtime_state: 'failed' },
    { scene_code: 'TEST', room_id: 'Room8', job_id: latest, runtime_state: 'failed' },
  ] }}><ResultsPage /></Context.Provider></MemoryRouter>)
  await screen.findByText('查看浏览器保存的原提交任务')
  expect(fetcher.mock.calls[0][0]).toContain(`/${latest}/report?`)
  expect(screen.getByText('查看浏览器保存的原提交任务').getAttribute('href')).toContain(old)
})
