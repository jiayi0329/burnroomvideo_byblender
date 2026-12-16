import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Context, empty } from '@/features/resources/context'
import { TestSubmissionPanel } from './TestSubmissionPanel'
import {
  testPayload,
  v15Payload,
  submitTest,
  restoreSubmission,
  submissionSlot,
} from './submission'
import { validV15Profile, baselineId } from './v15'
import { controlledPayload } from './submission'
import { controlledDefaults } from './controlled'
import { validateTestBody, submissionAllowed, requestLog } from '../../../local/readonly-proxy'

it('没有旧记录或未开放渲染时仍允许只读导出诊断', () => {
  render(
    <MemoryRouter>
      <Context.Provider value={empty}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>,
  )
  fireEvent.click(screen.getByText('旧提交记录只读核对'))
  const button = screen.getByRole('button', { name: '导出旧提交核对文件' }) as HTMLButtonElement
  expect(button.disabled).toBe(false)
  expect(screen.getByText(/仍可导出诊断区分记录缺失/)).toBeTruthy()
})
beforeEach(() => {
  const values = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
      clear: () => values.clear(),
    },
  })
})
it('旧键受控参数决定时序与摘要，不误用当前默认滑块，且不自动发送请求', () => {
  const payload = controlledPayload(source, { ...controlledDefaults, spread_duration_s: 5, flame_height_scale: 1.2 })
  localStorage.setItem(submissionSlot, JSON.stringify({ key: 'original-key-12345', payload }))
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><Context.Provider value={{ ...empty, status: 'connected', source }}><TestSubmissionPanel /></Context.Provider></MemoryRouter>)
  expect(screen.getByText(/5–10秒主要蔓延/)).toBeTruthy()
  expect(screen.getByText('浏览器原待核对提交（复用原键）')).toBeTruthy()
  expect((screen.getByRole('slider', { name: '火舌高度倍率' }) as HTMLInputElement).value).toBe('1.2')
  expect(fetcher).not.toHaveBeenCalled()
})
it('旧键来源与当前浏览来源冲突时摘要保留旧场景并阻止提交', () => {
  const payload = v15Payload({ ...source, scene_code: 'original-scene' })
  localStorage.setItem(submissionSlot, JSON.stringify({ key: 'original-key-12345', payload }))
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><Context.Provider value={{ ...empty, status: 'connected', source, v15Enabled: true }}><TestSubmissionPanel /></Context.Provider></MemoryRouter>)
  expect(screen.getByText('original-scene / Room8')).toBeTruthy()
  expect(screen.getByText(/旧提交与当前资产版本不一致/)).toBeTruthy()
  expect((screen.getByRole('button', { name: '确认复用原键核对提交' }) as HTMLButtonElement).disabled).toBe(true)
  expect(fetcher).not.toHaveBeenCalled()
})
it('V15只接受完整固定契约，不可混用R3机位/审批、自由参数或不同基线', () => {
  const payload = v15Payload(source)
  expect(validateTestBody(payload)).toEqual(payload)
  for (const change of [
    { preset: 'test' },
    { camera_mode: 'overview' },
    { baseline_id: 'other' },
    { approval_job_id: 'old-r3-job' },
    { fps: 12 },
    { confirm_render: false },
  ])
    expect(() => validateTestBody({ ...payload, ...change })).toThrow()
})
it('本机代理按方案分别放行，R3开关不能放行V15，V15开关不能放行R3', () => {
  const v15 = v15Payload(source),
    r3 = testPayload(source, 'overview')
  expect(submissionAllowed(v15, {})).toBe(false)
  expect(submissionAllowed(v15, { ROOM_TEST_SUBMIT_ENABLED: '1' })).toBe(false)
  expect(submissionAllowed(r3, { ROOM_V15_SUBMIT_ENABLED: '1' })).toBe(false)
  expect(submissionAllowed(v15, { ROOM_V15_SUBMIT_ENABLED: '1' })).toBe(true)
  expect(submissionAllowed(r3, { ROOM_TEST_SUBMIT_ENABLED: '1' })).toBe(true)
})
it('V15能力缺字段、被关闭或规格改变时保持禁用', () => {
  const profile = {
    enabled: true,
    baseline_id: baselineId,
    preset: 'story18',
    camera_mode: 'storyboard',
    duration_seconds: 18,
    fps: 24,
    frame_count: 432,
    cut_seconds: 5,
    resolution: [1280, 720],
    private_inputs_configured: true,
    code_available: true,
    custom_parameters_enabled: false,
    requires_confirmation: true,
    requires_idempotency_key: true,
  }
  expect(validV15Profile(profile)).toBe(true)
  for (const key of Object.keys(profile)) {
    const changed = { ...profile } as Record<string, unknown>
    delete changed[key]
    expect(validV15Profile(changed)).toBe(false)
  }
  expect(validV15Profile({ ...profile, enabled: false })).toBe(false)
  expect(validV15Profile({ ...profile, frame_count: 288 })).toBe(false)
})
it('确认绑定当前来源版本和方案，切换资产必须重新确认', () => {
  const props = { ...empty, status: 'connected' as const, source, v15Enabled: true }
  const wrapper = (asset: string) => (
    <MemoryRouter>
      <Context.Provider value={{ ...props, source: { ...source, asset_version: asset } }}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>
  )
  const view = render(wrapper(source.asset_version))
  fireEvent.click(screen.getByRole('checkbox'))
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(false)
  view.rerender(wrapper('other-version'))
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(true)
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
})

it('已有V15任务号时保持查看原任务，不能从同一浏览器生成第二个V15键', () => {
  window.localStorage.setItem(
    submissionSlot,
    JSON.stringify({
      key: 'fixture-existing-key',
      payload: v15Payload(source),
      job_id: 'fixture-existing-job',
    }),
  )
  const fetcher = vi.fn()
  vi.stubGlobal('fetch', fetcher)
  render(
    <MemoryRouter>
      <Context.Provider value={{ ...empty, status: 'connected', source, v15Enabled: true }}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>,
  )
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(true)
  expect(screen.getByText(/本浏览器已有V15任务记录/)).toBeTruthy()
  expect(restoreSubmission()?.job_id).toBe('fixture-existing-job')
  expect(fetcher).not.toHaveBeenCalled()
})
it('V15超时后原配置/原键恢复，禁止额外字段进入网络请求', async () => {
  const pending = { key: 'v15-fixture-key', payload: v15Payload(source) }
  const fetcher = vi.fn().mockRejectedValue(Error('offline'))
  await expect(submitTest(pending, fetcher)).rejects.toMatchObject({ ambiguous: true })
  expect(restoreSubmission()).toEqual(pending)
  expect(fetcher).toHaveBeenCalledOnce()
  const forged = { ...pending, payload: { ...pending.payload, fps: 12 } }
  await expect(submitTest(forged, fetcher)).rejects.toMatchObject({ ambiguous: false })
  expect(fetcher).toHaveBeenCalledOnce()
})
it('输入组装409保留原键并提示检查可能已创建的失败任务', async () => {
  const pending = { key: 'v15-failed-assembly', payload: v15Payload(source) }
  const fetcher = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ detail: { code: 'job_inputs_or_evidence_invalid' } }), {
      status: 409,
      headers: { 'X-Request-ID': 'fixture-request' },
    }),
  )
  await expect(submitTest(pending, fetcher)).rejects.toMatchObject({
    message: expect.stringContaining('可能已创建失败任务'),
    requestId: 'fixture-request',
  })
  expect(restoreSubmission()).toEqual(pending)
  expect(fetcher).toHaveBeenCalledOnce()
})
it('R3已开启不能授权V15；V15明确确认后提交固定分镜一次', async () => {
  const fetcher = vi.fn().mockResolvedValue(
    new Response(
      JSON.stringify({
        job_id: 'v15-fixture-job',
        scene_code: source.scene_code,
        room_id: 'Room8',
      }),
      { status: 202 },
    ),
  )
  vi.stubGlobal('fetch', fetcher)
  const props = {
    ...empty,
    status: 'connected' as const,
    source,
    submitEnabled: true,
    renderEnabled: true,
    allowedCameras: ['overview' as const],
    v15Enabled: false,
  }
  const wrapper = (enabled: boolean) => (
    <MemoryRouter>
      <Context.Provider value={{ ...props, v15Enabled: enabled }}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>
  )
  const view = render(wrapper(false))
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(true)
  view.rerender(wrapper(true))
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(screen.getByRole('button', { name: '确认并提交V15渲染' }))
  await waitFor(() => expect(restoreSubmission()?.job_id).toBe('v15-fixture-job'))
  expect(fetcher).toHaveBeenCalledOnce()
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual(v15Payload(source))
})
afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.unstubAllGlobals()
})
const source = {
  scene_code: 'fixture-scene',
  room_id: 'Room8',
  database_room_id: 1,
  asset_version: 'fixture-version',
  layout_version_id: 1,
}
it('受控参数必须核对配置，修改后撤销确认，配置核对不创建任务', async () => {
  const fetcher = vi.fn<typeof fetch>(
    async () =>
      new Response(
        JSON.stringify({
          scope: 'configuration_only_not_asset_or_gpu_preflight',
          creates_task: false,
          parameter_snapshot: { parameters: { smoke_density_scale: 1, exposure_ev: 0 } },
        }),
      ),
  )
  vi.stubGlobal('fetch', fetcher)
  render(
    <MemoryRouter>
      <Context.Provider
        value={{
          ...empty,
          source,
          status: 'connected',
          controlledAvailable: true,
          controlledEnabled: true,
        }}
      >
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>,
  )
  fireEvent.change(screen.getByRole('combobox', { name: '渲染方案' }), {
    target: { value: 'v15_controlled' },
  })
  expect((screen.getByRole('checkbox') as HTMLInputElement).disabled).toBe(true)
  fireEvent.click(screen.getByRole('button', { name: '核对实际配置（不渲染）' }))
  await waitFor(() =>
    expect((screen.getByRole('checkbox') as HTMLInputElement).disabled).toBe(false),
  )
  expect(fetcher.mock.calls[0]?.[0]).toBe('/api/room-jobs/controlled-preflight')
  expect(window.localStorage.getItem(submissionSlot)).toBe(null)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.change(screen.getByRole('slider', { name: '黑烟密度倍率' }), {
    target: { value: '1.2' },
  })
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
  expect((screen.getByRole('checkbox') as HTMLInputElement).disabled).toBe(true)
})
it('受控参数开关独立，代理日志带配置核对操作及请求编号', () => {
  const body = controlledPayload(source, { smoke_density_scale: 1.2, exposure_ev: 0.1 })
  expect(validateTestBody(body)).toEqual(body)
  expect(submissionAllowed(body, { ROOM_V15_SUBMIT_ENABLED: '1' })).toBe(false)
  expect(submissionAllowed(body, { ROOM_V15_CONTROLLED_SUBMIT_ENABLED: '1' })).toBe(true)
  expect(
    requestLog('trace', true, 1, 'POST', 'request', undefined, 'frontend.parameter_preflight'),
  ).toMatchObject({
    operation: 'frontend.parameter_preflight',
    request_id: 'request',
    event: 'success',
  })
})
it('只构造test白名单，代理拒绝正式档与自由参数', () => {
  const payload = testPayload(source, 'overview')
  expect(validateTestBody(payload)).toEqual(payload)
  for (const change of [
    { preset: 'final' },
    { fire_density: 50 },
    { confirm_render: false },
    { camera_mode: 'evil' },
  ])
    expect(() => validateTestBody({ ...payload, ...change })).toThrow()
})
it('提交代理日志只关联真实上游ID与耗时，不含正文、幂等键或签名', () => {
  const log = requestLog('fixture-trace', true, 12, 'POST', 'fixture-request', 'fixture-job')
  expect(log).toMatchObject({
    operation: 'frontend.test_submit',
    stage: 'http',
    trace_id: 'fixture-trace',
    request_id: 'fixture-request',
    job_id: 'fixture-job',
    duration_ms: 12,
    event: 'success',
  })
  expect(requestLog('fixture-trace', false, 1, 'POST')).not.toHaveProperty('request_id')
  expect(JSON.stringify(log)).not.toMatch(/Authorization|signature|headers|body|Idempotency/)
})
it('响应不明保留原键，不自动重试；人工复用原键得到真实返回ID', async () => {
  const pending = { key: 'fixture-key-01', payload: testPayload(source, 'overview') },
    failed = vi.fn().mockRejectedValue(Error('private error'))
  await expect(submitTest(pending, failed)).rejects.toMatchObject({ ambiguous: true })
  expect(failed).toHaveBeenCalledOnce()
  expect(restoreSubmission()?.key).toBe(pending.key)
  const accepted = vi
    .fn()
    .mockResolvedValue(
      new Response(
        JSON.stringify({ job_id: 'fixture-job', scene_code: source.scene_code, room_id: 'Room8' }),
        { status: 202, headers: { 'X-Request-ID': 'actual-fixture-request' } },
      ),
    )
  const result = await submitTest(restoreSubmission()!, accepted)
  expect(result.request_id).toBe('actual-fixture-request')
  expect(result.job_id).toBe('fixture-job')
  expect(accepted.mock.calls[0][1].headers['Idempotency-Key']).toBe(pending.key)
})
it('未批准时按钮禁用；明确确认后快速重复点击仅产生一次POST', async () => {
  let release: (v: Response) => void = () => {}
  const fetcher = vi.fn(
    (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Promise<Response>((resolve) => {
        release = resolve
      }),
  )
  vi.stubGlobal('fetch', fetcher)
  const props = {
    ...empty,
    status: 'connected' as const,
    source,
    submitEnabled: false,
    renderEnabled: true,
    allowedCameras: ['overview' as const],
  }
  const { rerender } = render(
    <MemoryRouter>
      <Context.Provider value={props}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>,
  )
  expect(
    (screen.getByRole('button', { name: '确认并提交V15渲染' }) as HTMLButtonElement).disabled,
  ).toBe(true)
  rerender(
    <MemoryRouter>
      <Context.Provider value={{ ...props, submitEnabled: true }}>
        <TestSubmissionPanel />
      </Context.Provider>
    </MemoryRouter>,
  )
  fireEvent.change(screen.getByRole('combobox', { name: '渲染方案' }), { target: { value: 'r3' } })
  fireEvent.click(screen.getByRole('checkbox'))
  const button = screen.getByRole('button', { name: '确认并提交测试渲染' })
  fireEvent.click(button)
  fireEvent.click(button)
  expect(fetcher).toHaveBeenCalledOnce()
  expect(JSON.parse(fetcher.mock.calls[0]?.[1]?.body as string).preset).toBe('test')
  release(
    new Response(
      JSON.stringify({ job_id: 'fixture-job', scene_code: source.scene_code, room_id: 'Room8' }),
      { status: 202 },
    ),
  )
  await waitFor(() =>
    expect(JSON.parse(window.localStorage.getItem(submissionSlot)!).job_id).toBe('fixture-job'),
  )
})
