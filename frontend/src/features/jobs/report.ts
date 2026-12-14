import { controlledParameters, controlledProfile, type ControlledParameters } from './controlled'
export interface JobReport {
  identity: { scene_code: string; room_id: 'Room8'; job_id: string; asset_version: string }
  configuration: {
    configuration_sha256: string
    baseline_id?: string
    controlled_parameters?: { profile_id: string; parameters: ControlledParameters; sha256: string }
  }
  runtime: {
    state: string
    phase?: string
    completed_frames: number
    total_frames: number
    elapsed_seconds: number | null
  }
  technical: { status: 'passed' | 'not_completed'; checks: Record<string, string> }
  human_review: { status: string; reviewed_at?: string; identity_authenticated: false }
  video: { status: string; url: string | null; sha256?: string; bytes?: number }
  resources: {
    status: string
    samples?: number
    rss_max_bytes?: number
    cpu_seconds_max?: number
    gpu_used_mb_max?: number
  }
  failure: { code: string; message: string } | null
  trace: {
    submission: { trace_id?: string; request_id?: string }
    report_request: { trace_id?: string; request_id?: string }
  }
  operations: {
    available: boolean
    truncated: boolean
    events: {
      ts: string
      stage: string
      event: string
      duration_ms?: number
      error_code?: string
    }[]
  }
}
const object = (v: unknown): Record<string, unknown> => {
  if (!v || typeof v !== 'object' || Array.isArray(v)) throw Error('报告结构无效')
  return v as Record<string, unknown>
}
const member = (v: unknown, allowed: string[]) => {
  if (typeof v !== 'string' || !allowed.includes(v)) throw Error('报告状态无效')
  return v
}
const text = (v: unknown, max = 256) => {
  if (typeof v !== 'string' || v.length > max) throw Error('报告字段无效')
  return v
}
const number = (v: unknown) => {
  if (typeof v !== 'number' || !Number.isFinite(v) || v < 0) throw Error('报告数值无效')
  return v
}
const token = (v: unknown) => {
  const s = text(v, 96)
  if (!/^[A-Za-z0-9_.:-]+$/.test(s)) throw Error('报告标识无效')
  return s
}
const sha = (v: unknown) => {
  const s = text(v, 64)
  if (!/^[a-f0-9]{64}$/.test(s)) throw Error('报告指纹无效')
  return s
}
function parseControlled(value: unknown) {
  const p = object(value)
  if (p.profile_id !== controlledProfile || p.schema_version !== 1) throw Error('受控参数版本无效')
  const units = object(p.units)
  if (units.smoke_density_scale !== 'multiplier' || units.exposure_ev !== 'EV')
    throw Error('参数单位无效')
  if (
    units.flame_height_scale !== 'multiplier' ||
    units.fire_emission_scale !== 'multiplier' ||
    units.spread_duration_s !== 'seconds'
  )
    throw Error('火焰参数单位无效')
  return {
    profile_id: controlledProfile,
    parameters: controlledParameters(p.parameters),
    sha256: sha(p.sha256),
  }
}
export const checkNames: Record<string, string> = {
  snapshot_signature: '配置快照指纹',
  worker_completed: '渲染进程完成',
  protected_inputs: '保护输入不变',
  frame_sequence: '帧序列',
  video_metadata: '视频元数据',
  full_decode_receipt: '完整解码回执',
  video_bytes: '当前视频字节',
}
export const reviewLabels: Record<string, string> = {
  not_recorded: '未记录',
  unverified_record: '旧记录未绑定当前视频',
  invalid_record: '审核记录无效',
  approved: '文件记录：认可',
  rejected: '文件记录：不认可',
}
export const phases: Record<string, string> = {
  api_launch: '任务启动',
  parent_handoff: '后台交接',
  input_verification: '输入核验',
  engine_launch: '引擎启动',
  engine_preparation: '场景准备',
  frame_rendering: '逐帧渲染',
  video_encoding: '视频编码',
  result_verification: '成果校验',
  result_ready: '成果就绪',
}
export function parseReport(value: unknown, scene: string, job: string): JobReport {
  const v = object(value),
    identity = object(v.identity),
    configuration = object(v.configuration),
    runtime = object(v.runtime),
    technical = object(v.technical),
    review = object(v.human_review),
    video = object(v.video),
    resources = object(v.resources),
    trace = object(v.trace),
    operations = object(v.operations)
  if (
    v.schema_version !== 1 ||
    identity.scene_code !== scene ||
    identity.job_id !== job ||
    identity.room_id !== 'Room8' ||
    review.identity_authenticated !== false
  )
    throw Error('报告不属于当前任务或契约不兼容')
  const checks: Record<string, string> = {}
  const rawChecks = object(technical.checks)
  for (const k of Object.keys(checkNames))
    if (k in rawChecks)
      checks[k] = member(rawChecks[k], ['passed', 'failed', 'not_recorded', 'not_applicable'])
  const videoStatus = member(video.status, [
    'pending',
    'not_ready',
    'not_applicable',
    'verified',
    'invalid',
  ])
  const expected = `/api/room-jobs/${job}/video?scene_code=${encodeURIComponent(scene)}&room_id=Room8`
  if (videoStatus === 'verified' ? video.url !== expected : video.url !== null)
    throw Error('视频地址与核验状态不一致')
  const ids = (raw: unknown) => {
    const source = object(raw)
    return {
      ...(source.trace_id !== undefined ? { trace_id: token(source.trace_id) } : {}),
      ...(source.request_id !== undefined ? { request_id: token(source.request_id) } : {}),
    }
  }
  const metrics: JobReport['resources'] = {
    status: member(resources.status, ['recorded', 'not_recorded']),
  }
  for (const key of ['samples', 'rss_max_bytes', 'cpu_seconds_max', 'gpu_used_mb_max'] as const)
    if (resources[key] !== undefined) metrics[key] = number(resources[key])
  if (
    !Array.isArray(operations.events) ||
    operations.events.length > 40 ||
    typeof operations.available !== 'boolean' ||
    typeof operations.truncated !== 'boolean'
  )
    throw Error('报告事件列表无效')
  return {
    identity: {
      scene_code: scene,
      room_id: 'Room8',
      job_id: job,
      asset_version: token(identity.asset_version),
    },
    configuration: {
      configuration_sha256: sha(configuration.configuration_sha256),
      ...(configuration.controlled_parameters !== undefined
        ? { controlled_parameters: parseControlled(configuration.controlled_parameters) }
        : {}),
      ...(configuration.baseline_id !== undefined
        ? { baseline_id: token(configuration.baseline_id) }
        : {}),
    },
    runtime: {
      state: member(runtime.state, [
        'created',
        'preparing',
        'rendering',
        'encoding',
        'awaiting_visual_review',
        'failed',
        'interrupted',
        'unknown',
      ]),
      ...(runtime.phase !== undefined ? { phase: member(runtime.phase, Object.keys(phases)) } : {}),
      completed_frames: number(runtime.completed_frames),
      total_frames: number(runtime.total_frames),
      elapsed_seconds: runtime.elapsed_seconds === null ? null : number(runtime.elapsed_seconds),
    },
    technical: {
      status: member(technical.status, [
        'passed',
        'not_completed',
      ]) as JobReport['technical']['status'],
      checks,
    },
    human_review: {
      status: member(review.status, [
        'not_recorded',
        'unverified_record',
        'invalid_record',
        'approved',
        'rejected',
      ]),
      identity_authenticated: false,
      ...(review.reviewed_at !== undefined ? { reviewed_at: text(review.reviewed_at, 64) } : {}),
    },
    video: {
      status: videoStatus,
      url: videoStatus === 'verified' ? expected : null,
      ...(video.sha256 !== undefined ? { sha256: sha(video.sha256) } : {}),
      ...(video.bytes !== undefined ? { bytes: number(video.bytes) } : {}),
    },
    resources: metrics,
    failure:
      v.failure === null
        ? null
        : { code: token(object(v.failure).code), message: text(object(v.failure).message, 512) },
    trace: { submission: ids(trace.submission), report_request: ids(trace.report_request) },
    operations: {
      available: operations.available,
      truncated: operations.truncated,
      events: operations.events.map((raw) => {
        const e = object(raw)
        if (e.job_id !== job || e.operation !== 'room.api.v15') throw Error('事件归属无效')
        return {
          ts: text(e.ts, 64),
          stage: token(e.stage),
          event: token(e.event),
          ...(e.duration_ms !== undefined ? { duration_ms: number(e.duration_ms) } : {}),
          ...(e.error_code !== undefined ? { error_code: token(e.error_code) } : {}),
        }
      }),
    },
  }
}
