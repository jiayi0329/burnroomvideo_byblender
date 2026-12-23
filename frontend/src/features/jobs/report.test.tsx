import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { parseReport } from './report'
import { useReport } from './useReport'
import { ResultsPage } from '@/pages/ResultsPage'
import { Context, empty } from '@/features/resources/context'
import { allowedApiPath, requestLog } from '../../../local/readonly-proxy'
import { createApiClient } from '@/lib/api/client'

// Synthetic contract evidence; not real render output or an application data fallback.
const scene = 'fixture-scene',
  job = 'fixture-job'
const url = `/api/room-jobs/${job}/video?scene_code=${scene}&room_id=Room8`
function fixture() {
  return {
    schema_version: 1,
    identity: {
      scene_code: scene,
      room_id: 'Room8',
      job_id: job,
      asset_version: 'fixture-version',
    },
    configuration: { configuration_sha256: 'a'.repeat(64), baseline_id: 'room8-v15-18s-movie03' },
    runtime: {
      state: 'awaiting_visual_review',
      completed_frames: 432,
      total_frames: 432,
      elapsed_seconds: 20,
      phase: 'result_ready',
    },
    technical: {
      status: 'passed',
      checks: { snapshot_signature: 'passed', video_bytes: 'passed' },
    },
    human_review: { status: 'not_recorded', identity_authenticated: false },
    video: { status: 'verified', url, sha256: 'b'.repeat(64), bytes: 100 },
    resources: { status: 'not_recorded' },
    failure: null,
    trace: {
      submission: { trace_id: 'original-trace', request_id: 'original-request' },
      report_request: { trace_id: 'report-trace', request_id: 'report-request' },
    },
    operations: { available: false, truncated: false, events: [] },
  }
}
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
it('只允许精确report读路由，拒绝任意附件和旧渲染路由', () => {
  expect(allowedApiPath(`/api/room-jobs/${job}/report`)).toBe(true)
  expect(allowedApiPath(`/api/room-jobs/${job}/operations.jsonl`)).toBe(false)
  expect(allowedApiPath('/api/render')).toBe(false)
})
it('报告读取日志关联实际request_id和本次trace，不记录报告正文', async () => {
  const sink = vi.fn()
  const fetcher = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(fixture()), {
      headers: { 'X-Request-ID': 'actual-report-request' },
    }),
  )
  await createApiClient({ enabled: true, fetcher, sink }).read(
    `/api/room-jobs/${job}/report?scene_code=${scene}&room_id=Room8`,
  )
  const event = sink.mock.calls[0][0]
  expect(event).toMatchObject({
    operation: 'api_read',
    stage: 'http',
    result: 'success',
    request_id: 'actual-report-request',
  })
  expect(fetcher.mock.calls[0][1].headers['X-Trace-ID']).toBe(event.trace_id)
  const log = requestLog(event.trace_id, true, event.duration_ms, 'GET', event.request_id, job)
  expect(log).toMatchObject({
    operation: 'frontend.read_proxy',
    job_id: job,
    request_id: 'actual-report-request',
    event: 'success',
  })
  expect(log.ts).toBeTruthy()
  expect(log.duration_ms).toBeGreaterThanOrEqual(0)
  expect(JSON.stringify(log)).not.toMatch(
    /configuration_sha256|original-trace|signature|Authorization|headers|body/,
  )
})
it('技术完成与人工审核、提交追踪与报告追踪分离，不补造资源', () => {
  const report = parseReport(fixture(), scene, job)
  expect(report.technical.status).toBe('passed')
  expect(report.human_review.status).toBe('not_recorded')
  expect(report.trace.submission.request_id).toBe('original-request')
  expect(report.trace.report_request.request_id).toBe('report-request')
  expect(report.resources).not.toHaveProperty('gpu_used_mb_max')
})
it('拒绝跨任务、未知契约、伪造视频URL与非有限资源', () => {
  for (const value of [
    { ...fixture(), schema_version: 2 },
    { ...fixture(), identity: { ...fixture().identity, job_id: 'another-job' } },
    { ...fixture(), video: { status: 'verified', url: 'https://private/video' } },
    { ...fixture(), video: { status: 'invalid', url } },
    { ...fixture(), resources: { status: 'recorded', gpu_used_mb_max: Infinity } },
  ])
    expect(() => parseReport(value, scene, job)).toThrow()
})
it('切换任务时取消旧读取，旧响应不能覆盖新任务报告', async () => {
  let resolveOld: (v: Response) => void = () => {}
  const fetcher = vi.fn((path: string) =>
    path.includes(`/${job}/`)
      ? new Promise<Response>((resolve) => {
          resolveOld = resolve
        })
      : Promise.resolve(
          new Response(
            JSON.stringify({
              ...fixture(),
              identity: { ...fixture().identity, job_id: 'new-job' },
              video: { status: 'pending', url: null },
            }),
          ),
        ),
  )
  vi.stubGlobal('fetch', fetcher)
  const view = renderHook(({ id }) => useReport(scene, id), { initialProps: { id: job } })
  await waitFor(() => expect(fetcher).toHaveBeenCalledOnce())
  view.rerender({ id: 'new-job' })
  expect(view.result.current.report).toBeUndefined()
  await waitFor(() => expect(view.result.current.report?.identity.job_id).toBe('new-job'))
  resolveOld(new Response(JSON.stringify(fixture())))
  await waitFor(() => expect(view.result.current.report?.identity.job_id).toBe('new-job'))
  expect(fetcher.mock.calls).toHaveLength(2)
})
it('报告读取失败停止轮询，手动重取后才恢复且无POST', async () => {
  let failed = true
  const fetcher = vi.fn(async () =>
    failed ? new Response('{}', { status: 503 }) : new Response(JSON.stringify(fixture())),
  )
  vi.stubGlobal('fetch', fetcher)
  const view = renderHook(() => useReport(scene, job))
  await waitFor(() => expect(view.result.current.error).toBeTruthy())
  expect(view.result.current.report).toBeUndefined()
  expect(fetcher).toHaveBeenCalledOnce()
  failed = false
  view.result.current.refresh()
  await waitFor(() => expect(view.result.current.report?.video.status).toBe('verified'))
  expect(fetcher).toHaveBeenCalledTimes(2)
})
it('视频报告无效时禁止使用任务列表的旧视频地址', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () =>
        new Response(
          JSON.stringify({
            ...fixture(),
            video: { status: 'invalid', url: null },
            technical: { status: 'not_completed', checks: { video_bytes: 'failed' } },
          }),
        ),
    ),
  )
  render(
    <MemoryRouter>
      <Context.Provider
        value={{
          ...empty,
          jobs: [
            {
              job_id: job,
              scene_code: scene,
              runtime_state: 'awaiting_visual_review',
              technical_complete: true,
              preset: 'story18',
              video_url: url,
            },
          ],
        }}
      >
        <ResultsPage />
      </Context.Provider>
    </MemoryRouter>,
  )
  await screen.findByText('视频证据无效，禁止播放下载')
  expect(screen.queryByLabelText('归档任务视频')).toBeNull()
  expect(screen.queryByRole('link', { name: '下载已有视频' })).toBeNull()
})
it('报告恢复后显示核验视频、独立人工状态与实际资源；报告失败立即撤回播放', async () => {
  let fail = false
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      fail
        ? new Response('{}', { status: 503 })
        : new Response(
            JSON.stringify({
              ...fixture(),
              resources: {
                status: 'recorded',
                gpu_used_mb_max: 123,
                rss_max_bytes: 1048576,
                cpu_seconds_max: 2,
              },
            }),
          ),
    ),
  )
  render(
    <MemoryRouter>
      <Context.Provider
        value={{
          ...empty,
          jobs: [
            {
              job_id: job,
              scene_code: scene,
              runtime_state: 'awaiting_visual_review',
              technical_complete: true,
              preset: 'story18',
              video_url: url,
            },
          ],
        }}
      >
        <ResultsPage />
      </Context.Provider>
    </MemoryRouter>,
  )
  await screen.findByLabelText('归档任务视频')
  expect(screen.getByRole('link', { name: '下载已有视频' }).getAttribute('href')).toBe(url)
  fireEvent.click(screen.getByText('更多信息', { selector: 'summary' }))
  fireEvent.click(screen.getByText('查看本次配置', { selector: 'summary' }))
  expect(screen.getByRole('link', { name: '下载任务运行报告' }).getAttribute('href')).toContain(`/api/room-jobs/${job}/report?scene_code=${scene}`)
  expect(screen.getByRole('button', { name: '导出报告内配置摘要' })).toBeTruthy()
  expect(screen.getByText('123.0 MiB（可见设备总量，非本任务独占）')).toBeTruthy()
  expect(screen.getAllByText(/技术完成不等于人工认可/).length).toBeGreaterThan(0)
  fail = true
  fireEvent.click(screen.getByRole('button', { name: '重新读取报告' }))
  await screen.findAllByRole('alert')
  expect(screen.queryByLabelText('归档任务视频')).toBeNull()
  expect(screen.queryByRole('link', { name: '下载已有视频' })).toBeNull()
  expect(screen.queryByRole('link', { name: '下载任务运行报告' })).toBeNull()
  expect(screen.queryByRole('button', { name: '导出报告内配置摘要' })).toBeNull()
})
