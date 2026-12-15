import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, fireEvent } from '@testing-library/react'
import { SceneBuild } from './SceneBuild'
import { recorder } from '@/lib/telemetry/operations'

vi.mock('@/features/room-preview/RoomPreview', () => ({
  RoomPreview: (props: { correctScanTransmission?: boolean; modelUrl?: string }) => (
    <div
      data-testid="scan-preview"
      data-corrected={String(props.correctScanTransmission)}
      data-url={props.modelUrl}
    />
  ),
}))

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
const ids = {
  assetId: 'asset-' + 'a'.repeat(32),
  version: 'spatial-' + 'b'.repeat(32),
  reviewId: 'review-' + 'c'.repeat(32),
}
const task = {
  job_id: 'build-' + 'd'.repeat(32),
  version: ids.version,
  review_id: ids.reviewId,
  state: 'created',
  phase: 'reserved',
  technical_complete: false,
  outputs: [],
}
it('纯静态扫描已完成产物启用副本修正，预览不提交构建', async () => {
  storage()
  const fetcher = vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
    expect(init?.method).not.toBe('POST')
    return new Response(
      JSON.stringify({
        jobs: [
          {
            ...task,
            mode: 'static_scan',
            version: null,
            review_id: null,
            state: 'awaiting_visual_review',
            technical_complete: true,
          },
        ],
      }),
    )
  })
  vi.stubGlobal('fetch', fetcher)
  render(
    <SceneBuild
      assetId={ids.assetId}
      mode="static_scan"
      capability={{ submission_enabled: false }}
    />,
  )
  fireEvent.click(screen.getByRole('button', { name: '查询CPU构建任务' }))
  fireEvent.click(await screen.findByRole('button', { name: '查看派生GLB预览' }))
  expect(screen.getByTestId('scan-preview').getAttribute('data-corrected')).toBe('true')
  expect(screen.getByText(/仅在网页显示副本中校正透射/)).toBeTruthy()
  expect(fetcher).toHaveBeenCalledTimes(1)
})
it('纯静态模式独立确认米制，不提交房间/火源/屋顶字段', async () => {
  storage()
  let body: Record<string, unknown> | undefined
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
      body = JSON.parse(init?.body as string)
      return new Response(
        JSON.stringify({ ...task, mode: 'static_scan', version: null, review_id: null }),
        { status: 202 },
      )
    }),
  )
  render(
    <SceneBuild
      assetId={ids.assetId}
      mode="static_scan"
      capability={{ api_available: true, static_scan_available: true, submission_enabled: true }}
    />,
  )
  const submit = screen.getByRole('button', { name: '确认并提交CPU场景构建' }) as HTMLButtonElement
  fireEvent.click(screen.getByRole('checkbox', { name: /我已核对本扫描单位/ }))
  expect(submit.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox', { name: /确认仅为此扫描/ }))
  fireEvent.click(submit)
  await screen.findByText('CPU构建请求已受理；这不是火灾渲染任务。')
  expect(body).toEqual({
    mode: 'static_scan',
    units: 'metres',
    units_confirmed: true,
    confirmed: true,
  })
})
function storage() {
  const values = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => values.get(k) ?? null,
      setItem: (k: string, v: string) => values.set(k, v),
      removeItem: (k: string) => values.delete(k),
    },
  })
  return values
}
it('CPU构建明确确认后异步受理，查询实际完成结果后才显示下载', async () => {
  storage()
  let posts = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') {
        posts++
        expect(JSON.parse(init.body as string)).toEqual({
          version: ids.version,
          review_id: ids.reviewId,
          confirmed: true,
        })
        return new Response(JSON.stringify(task), { status: 202 })
      }
      return new Response(
        JSON.stringify({
          jobs: [
            {
              ...task,
              state: 'awaiting_visual_review',
              technical_complete: true,
              phase: 'technical_complete',
              outputs: [
                { file: 'scene.blend', sha256: 'e'.repeat(64), size_bytes: 20 },
                { file: 'scene.glb', sha256: 'f'.repeat(64), size_bytes: 30 },
              ],
            },
          ],
        }),
      )
    }),
  )
  render(<SceneBuild {...ids} capability={{ api_available: true, submission_enabled: true }} />)
  const submit = screen.getByRole('button', { name: '确认并提交CPU场景构建' }) as HTMLButtonElement
  expect(submit.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(submit)
  await screen.findByText('CPU构建请求已受理；这不是火灾渲染任务。')
  expect(submit.disabled).toBe(true)
  expect(screen.queryByRole('link', { name: 'scene.glb' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: '查询CPU构建任务' }))
  await screen.findByRole('link', { name: 'scene.glb' })
  expect(screen.getByRole('link', { name: '下载CPU构建报告' }).getAttribute('href')).toContain(
    '/scene-builds/build-',
  )
  expect(posts).toBe(1)
  const recorded = vi.spyOn(recorder, 'record')
  fireEvent.click(screen.getByRole('button', { name: '查看派生GLB预览' }))
  expect(screen.getByTestId('scan-preview').getAttribute('data-corrected')).toBe('true')
  expect(screen.getByTestId('scan-preview').getAttribute('data-url')).toBe(
    `/api/model-assets/${ids.assetId}/scene-builds/${task.job_id}/files/scene.glb`,
  )
  expect(recorded).toHaveBeenCalledWith('resource_select', expect.any(Function))
  expect(posts).toBe(1)
})
it('CPU提交未知结果保留同键，关闭开关不允许提交', async () => {
  const values = storage(),
    keys: string[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_path: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') {
        keys.push((init.headers as Record<string, string>)['Idempotency-Key'])
        throw Error('offline')
      }
      return new Response('{"jobs":[]}')
    }),
  )
  const view = render(
    <SceneBuild {...ids} capability={{ api_available: true, submission_enabled: true }} />,
  )
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: '确认并提交CPU场景构建' }))
  await screen.findByText(/连接中断，已停止轮询/)
  expect(values.size).toBe(1)
  fireEvent.click(screen.getByRole('button', { name: '确认并提交CPU场景构建' }))
  await screen.findByText(/连接中断，已停止轮询/)
  expect(keys.length).toBe(2)
  expect(keys[0]).toBe(keys[1])
  view.rerender(
    <SceneBuild {...ids} capability={{ api_available: true, submission_enabled: false }} />,
  )
  expect(
    (screen.getByRole('button', { name: '确认并提交CPU场景构建' }) as HTMLButtonElement).disabled,
  ).toBe(true)
})
