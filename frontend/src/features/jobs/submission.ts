import type { Source } from '@/features/resources/contracts'
import { baselineId } from './v15'
import { controlledParameters, type ControlledParameters } from './controlled'
export interface TestPayload {
  scene_code: string
  room_id: 'Room8'
  asset_version: string
  layout_version_id: number
  style_preset: 'r3'
  preset: 'test'
  camera_mode: 'overview' | 'closeup'
  confirm_render: true
}
export interface PendingSubmission {
  key: string
  payload: TestPayload | V15Payload | ControlledPayload
  job_id?: string
  trace_id?: string
  request_id?: string
  submission_trace_id?: string
}
export type V15Payload = Omit<TestPayload, 'style_preset' | 'preset' | 'camera_mode'> & {
  style_preset: 'v15'
  preset: 'story18'
  camera_mode: 'storyboard'
  baseline_id: typeof baselineId
}
export function v15Payload(
  source: Pick<Source, 'scene_code' | 'room_id' | 'asset_version' | 'layout_version_id'>,
): V15Payload {
  return {
    ...testPayload(source, 'overview'),
    style_preset: 'v15',
    preset: 'story18',
    camera_mode: 'storyboard',
    baseline_id: baselineId,
  }
}
export type ControlledPayload = Omit<V15Payload, 'style_preset'> & {
  style_preset: 'v15_controlled'
  parameters: ControlledParameters
}
export function controlledPayload(
  source: Pick<Source, 'scene_code' | 'room_id' | 'asset_version' | 'layout_version_id'>,
  parameters: ControlledParameters,
): ControlledPayload {
  return {
    ...v15Payload(source),
    style_preset: 'v15_controlled',
    parameters: controlledParameters(parameters),
  }
}
function canonicalPayload(payload: PendingSubmission['payload']) {
  return payload.style_preset === 'v15_controlled'
    ? controlledPayload(payload, payload.parameters)
    : payload.style_preset === 'v15'
      ? v15Payload(payload)
      : testPayload(payload, payload.camera_mode)
}
export const submissionSlot = 'burnscape.test-submission.v1'
export function testPayload(
  source: Pick<Source, 'scene_code' | 'room_id' | 'asset_version' | 'layout_version_id'>,
  camera: string,
): TestPayload {
  if (
    !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(source.scene_code) ||
    !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(source.asset_version) ||
    !Number.isInteger(source.layout_version_id) ||
    source.layout_version_id < 1 ||
    source.room_id !== 'Room8' ||
    !['overview', 'closeup'].includes(camera)
  )
    throw Error('只允许Room8受控测试配置')
  return {
    scene_code: source.scene_code,
    room_id: 'Room8',
    asset_version: source.asset_version,
    layout_version_id: source.layout_version_id,
    style_preset: 'r3',
    preset: 'test',
    camera_mode: camera as TestPayload['camera_mode'],
    confirm_render: true,
  }
}
export function restoreSubmission(): PendingSubmission | undefined {
  try {
    const p = JSON.parse(window.localStorage.getItem(submissionSlot) ?? 'null')
    if (
      !p ||
      !/^[-a-zA-Z0-9_]{8,96}$/.test(p.key) ||
      !p.payload ||
      (p.job_id !== undefined &&
        (typeof p.job_id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(p.job_id))) ||
      JSON.stringify(canonicalPayload(p.payload)) !== JSON.stringify(p.payload)
    )
      return
    return p
  } catch {
    return
  }
}
export class SubmissionError extends Error {
  traceId?: string
  requestId?: string
  ambiguous: boolean
  constructor(message: string, ambiguous: boolean, trace?: string, request?: string) {
    super(message)
    this.ambiguous = ambiguous
    this.traceId = trace
    this.requestId = request
  }
}
const id = (value: string | null) =>
  value && /^[A-Za-z0-9_.:-]{1,96}$/.test(value) ? value : undefined
export async function submitTest(
  pending: PendingSubmission,
  fetcher: typeof fetch = fetch,
): Promise<PendingSubmission> {
  if (
    !/^[-a-zA-Z0-9_]{8,96}$/.test(pending.key) ||
    JSON.stringify(canonicalPayload(pending.payload)) !== JSON.stringify(pending.payload)
  )
    throw new SubmissionError('提交配置不属于固定白名单，未发送请求。', false)
  // Persist BEFORE the request. A failed storage write must not launch a job.
  window.localStorage.setItem(submissionSlot, JSON.stringify(pending))
  const trace = crypto.randomUUID()
  let response: Response
  try {
    response = await fetcher('/api/room-jobs', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': pending.key,
        'X-Trace-ID': trace,
      },
      body: JSON.stringify(pending.payload),
      signal: AbortSignal.timeout(15000),
    })
  } catch {
    throw new SubmissionError(
      '提交响应未确认。请勿新建请求；先检查任务历史，必要时明确确认后复用原提交键。',
      true,
      trace,
    )
  }
  const traceId = id(response.headers.get('X-Trace-ID')) ?? trace,
    requestId = id(response.headers.get('X-Request-ID'))
  if (!response.ok) {
    const code = await response
      .json()
      .then((v) => v.detail?.code ?? v.code)
      .catch(() => undefined)
    const messages: Record<string, string> = {
      v15_submission_disabled: '服务器尚未开放V15提交，请等待批准窗口。',
      v15_controlled_submission_disabled: '服务器尚未批准受控参数渲染，未放行本次提交。',
      v15_review_submission_blocked:
        '本轮提交校验未通过。请保留原键并核查记录，禁止新建第二个任务。',
      v15_private_inputs_not_configured: 'V15私有输入尚未配置，提交被阻止。',
      v15_private_inputs_changed: 'V15输入指纹已变化，必须重新核验。',
      v15_private_input_path_invalid: 'V15输入位置未通过安全校验。',
      v15_source_does_not_match_baseline: '所选资产与V15确认基线不一致。',
      v15_room_boundary_changed: '房间边界与V15基线不一致。',
      render_conflict_or_launcher_error: 'GPU忙碌或存在冲突任务，请查看任务中心。',
      job_inputs_or_evidence_invalid:
        '任务输入或组装校验失败；可能已创建失败任务。请保留原提交键并核查任务中心，勿重发。',
      render_conflict: 'GPU忙碌或存在冲突任务。',
      room_render_active: '已有房间渲染任务占用GPU，请到任务中心查看，禁止重复启动。',
      legacy_render_active: '服务器存在其他渲染任务，当前测试已被安全机制阻止。',
      render_submission_disabled: '服务器已关闭渲染提交入口，请等待批准窗口。',
      render_tools_unavailable: '服务器渲染工具不可用，未确认任务启动，请联系维护者核查。',
      registered_source_not_found: '所选来源已不可用，请重新获取场景，勿更换幂等键重发原请求。',
      registered_source_invalid: '已登记资产未通过后端预检，提交被拒绝。',
      catalog_unavailable: '资产目录或数据库查询不可用，提交结果请凭追踪编号核查。',
      submission_not_approved: '尚未批准真实GPU测试，提交入口关闭。',
      idempotency_key_reused_with_different_request: '提交键与原配置不一致，禁止换参数重复提交。',
    }
    throw new SubmissionError(
      messages[code] ?? `提交未成功（HTTP ${response.status}）。请凭追踪编号检查。`,
      response.status >= 500,
      traceId,
      requestId,
    )
  }
  const value = await response.json().catch(() => null)
  if (
    !value ||
    !/^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$/.test(value.job_id) ||
    value.scene_code !== pending.payload.scene_code ||
    value.room_id !== 'Room8'
  )
    throw new SubmissionError('响应格式无法确认，请先核对原请求。', true, traceId, requestId)
  const result = {
    ...pending,
    job_id: value.job_id,
    trace_id: traceId,
    request_id: requestId,
    submission_trace_id: id(value.submission_trace_id ?? null),
  }
  window.localStorage.setItem(submissionSlot, JSON.stringify(result))
  return result
}
