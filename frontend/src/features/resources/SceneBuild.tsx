import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { RoomPreview } from '@/features/room-preview/RoomPreview'
import { assetRequest, AssetRequestError } from './modelAssets'
import { recorder } from '@/lib/telemetry/operations'

export type BuildCapability = {
  api_available?: boolean
  static_scan_available?: boolean
  submission_enabled?: boolean
  budget?: {
    threads: number
    timeout_seconds: number
    memory_limit_bytes: number
    output_limit_bytes: number
  }
}
type BuildJob = {
  job_id: string
  version: string
  review_id: string
  mode?: string
  state: string
  phase?: string
  error_code?: string
  technical_complete: boolean
  elapsed_seconds?: number
  trace_id?: string
  request_id?: string
  outputs: { file: string; sha256: string; size_bytes: number }[]
}
const states: Record<string, string> = {
  created: '已登记，等待CPU构建',
  preparing: 'CPU构建中',
  awaiting_visual_review: '技术构建完成，待人工视觉审核',
  failed: '构建失败',
  interrupted: '构建中断',
}
const phases: Record<string, string> = {
  reserved: '任务登记',
  copy_verified_inputs: '复制并核对输入',
  blender_cpu_build: 'Blender CPU构建与导出',
  technical_complete: '产物技术校验完成',
  launch: '启动监督器',
  stopped: '停止执行',
}
const errors: Record<string, string> = {
  scene_build_submission_disabled: 'CPU构建提交窗口尚未启用。',
  scene_build_active: '该资产已有活动CPU构建任务，请查询已有任务。',
  scene_build_input_budget_exceeded: '资产超出首轮CPU构建预算，需另行审核。',
  scene_build_resource_busy: '原互斥锁或计算资源被占用，任务已停止，不会自动重试。',
  scene_build_permission_denied: '构建目录或原锁权限不足，需核查服务权限。',
  scene_build_timeout: 'CPU构建超时，已停止。',
  scene_build_blender_failed: 'Blender构建失败，请凭任务编号检查私有构建日志。',
  scene_build_output_changed: '产物SHA或大小不符，禁止预览和下载。',
  room_render_active: '存在活动渲染任务，本次CPU构建已停止。',
}

export function SceneBuild({
  assetId,
  version = '',
  reviewId = '',
  mode,
  capability,
}: {
  assetId: string
  version?: string
  reviewId?: string
  mode?: 'static_scan'
  capability: BuildCapability
}) {
  const base = `/api/model-assets/${assetId}/scene-builds`
  const slot =
    mode === 'static_scan'
      ? `burnscape.scene.build.${assetId}.static_scan`
      : `burnscape.scene.build.${assetId}.${version}.${reviewId}`
  const [unitsConfirmed, setUnitsConfirmed] = useState(false)
  const [job, setJob] = useState<BuildJob>(),
    [confirmed, setConfirmed] = useState(false),
    [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(''),
    [polling, setPolling] = useState(false),
    [preview, setPreview] = useState(false)
  const [queried, setQueried] = useState(false)
  const active = Boolean(job && ['created', 'preparing'].includes(job.state))
  const jobId = job?.job_id
  const blocked = busy ? '正在查询或提交，请等待当前操作结束。'
    : active ? '已有活动CPU构建，请查询原任务，不重复提交。'
      : !capability.submission_enabled ? 'CPU构建窗口关闭；可以查询、预览和下载已有成果。'
        : mode === 'static_scan' && !unitsConfirmed ? '请先确认扫描单位为米，原始坐标不会自动缩放。'
          : !confirmed ? '请勾选本次独立构建确认。' : ''
  function failure(e: unknown) {
    setMessage(
      e instanceof AssetRequestError
        ? `${errors[e.code] ?? '构建请求未确认，请查询原任务，不要换键重发。'}（${e.code}）追踪 ${e.traceId ?? '未提供'}；请求 ${e.requestId ?? '未提供'}`
        : '连接中断，已停止轮询。请查询原任务，不会自动重试构建。',
    )
  }
  useEffect(() => {
    if (!polling || !active || !jobId) return
    let live = true
    const timer = window.setInterval(() => {
      void assetRequest<BuildJob>(`${base}/${jobId}`)
        .then((result) => {
          if (live) setJob(result)
        })
        .catch((e) => {
          if (live) {
            setPolling(false)
            failure(e)
          }
        })
    }, 4000)
    return () => {
      live = false
      window.clearInterval(timer)
    }
  }, [polling, active, jobId, base])
  async function refresh() {
    setBusy(true)
    setPreview(false)
    try {
      const result = await assetRequest<{ jobs: BuildJob[] }>(base)
      const matching = result.jobs.filter((j) =>
        mode === 'static_scan'
          ? j.mode === 'static_scan'
          : j.version === version && j.review_id === reviewId,
      )
      const pending = JSON.parse(localStorage.getItem(slot) ?? 'null')
      setJob(matching.find((j) => j.job_id === pending?.job_id) ?? matching[0])
      setQueried(true)
      setPolling(true)
      setMessage(matching.length ? '已读取后端实际CPU构建任务。' : '当前核验记录尚无CPU构建任务。')
    } catch (e) {
      setJob(undefined)
      setPolling(false)
      failure(e)
    } finally {
      setBusy(false)
    }
  }
  async function submit() {
    if (blocked) return
    setBusy(true)
    setPreview(false)
    try {
      const body = JSON.stringify(
        mode === 'static_scan'
          ? { mode, units: 'metres', units_confirmed: true, confirmed: true }
          : { version, review_id: reviewId, confirmed: true },
      )
      const old = JSON.parse(localStorage.getItem(slot) ?? 'null')
      if (old && old.body !== body) throw Error('pending_changed')
      const pending = old ?? { key: crypto.randomUUID(), body }
      localStorage.setItem(slot, JSON.stringify(pending))
      const result = await assetRequest<BuildJob>(base, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': pending.key },
        body,
      })
      localStorage.setItem(slot, JSON.stringify({ ...pending, job_id: result.job_id }))
      setJob(result)
      setPolling(true)
      setConfirmed(false)
      setMessage('CPU构建请求已受理；这不是火灾渲染任务。')
    } catch (e) {
      setPolling(false)
      failure(e)
    } finally {
      setBusy(false)
    }
  }
  const budget = capability.budget
  return (
    <section className="scene-build">
      <h4>
        {mode === 'static_scan' ? '纯静态扫描导入（BLEND／GLB）' : '独立CPU场景构建（BLEND／GLB）'}
      </h4>
      {mode === 'static_scan' && (
        <>
          <p>导入完整扫描，不裁切、不设置起火点、层高或屋顶。OBJ不声明真实单位，必须人工核对。</p>
          <label className="confirmation">
            <input
              type="checkbox"
              checked={unitsConfirmed}
              disabled={busy || Boolean(active)}
              onChange={(e) => {
                setUnitsConfirmed(e.target.checked)
                setConfirmed(false)
              }}
            />
            我已核对本扫描单位为米；保持原始XYZ，不自动缩放
          </label>
        </>
      )}
      <p>
        仅复制核验输入、保留扫描几何/UV/材质、打包纹理并导出模型。不生成火烟、不渲染图片或视频。
      </p>
      {budget && (
        <p>
          预算：最多{budget.threads}线程、{Math.round(budget.memory_limit_bytes / 1024 ** 3)}
          GiB地址空间、{budget.timeout_seconds}秒、
          {Math.round(budget.output_limit_bytes / 1024 ** 3)}
          GiB任务目录。本资产结果以下方实际构建报告为准。
        </p>
      )}
      <Button variant="outline" disabled={busy} onClick={() => void refresh()}>
        查询CPU构建任务
      </Button>
      <label className="confirmation">
        <input
          type="checkbox"
          checked={confirmed}
          disabled={busy || Boolean(active) || !capability.submission_enabled}
          onChange={(e) => setConfirmed(e.target.checked)}
        />
        {mode === 'static_scan'
          ? '确认仅为此扫描构建独立静态BLEND／GLB，不设置火灾参数'
          : '确认仅为此空间版本与核验记录构建独立BLEND／GLB，不开放火灾渲染'}
      </label>
      <Button
        variant="outline"
        disabled={
          Boolean(blocked)
        }
        aria-describedby={`build-action-${assetId}-${reviewId || 'static'}`}
        onClick={() => void submit()}
      >
        确认并提交CPU场景构建
      </Button>
      <p className="action-explanation" id={`build-action-${assetId}-${reviewId || 'static'}`}>{blocked || '即将提交独立CPU任务，源资产与历史成果不会被覆盖；不生成火灾视频。'}</p>
      {!job && <p className="empty-state">{queried ? '已查询：当前输入尚无匹配构建任务。没有新建任务。' : '尚未读取当前输入对应的构建任务。先点击“查询CPU构建任务”，可恢复已有成果而不新建任务。'}</p>}
      {message && <p role="status">{message}</p>}
      {job && (
        <div className="processing-result">
          <p>
            任务 <code>{job.job_id}</code> · {states[job.state] ?? '未知状态，请核查'} ·{' '}
            {phases[job.phase ?? ''] ?? job.phase}
          </p>
          {job.elapsed_seconds !== undefined && <p>实际耗时 {job.elapsed_seconds.toFixed(2)} 秒</p>}
          <details><summary>任务追踪信息</summary><p>
            追踪 {job.trace_id ?? '未提供'}；请求 {job.request_id ?? '未提供'}
          </p></details>
          {job.error_code && (
            <p role="alert">
              {errors[job.error_code] ?? '构建失败，请检查任务报告与私有日志。'}（{job.error_code}）
            </p>
          )}
          {job.technical_complete && job.state === 'awaiting_visual_review' && (
            <>
              <p>技术校验通过；人工视觉审核未记录，新资产仍不可提交火灾渲染。</p>
              <a href={`${base}/${job.job_id}/report`} download={`${job.job_id}-report.json`}>
                下载CPU构建报告
              </a>
              {job.outputs.map((output) => (
                <p key={output.file}>
                  <a href={`${base}/${job.job_id}/files/${output.file}`} download>
                    {output.file}
                  </a>{' '}
                  · {(output.size_bytes / 1024 / 1024).toFixed(2)} MiB <span className="tiny">SHA：</span><code>{output.sha256}</code>
                </p>
              ))}
              <p>
                扫描派生模型预览仅在网页显示副本中校正透射，保留纹理、UV和原文件；不代表人工视觉审核已通过。
              </p>
              <Button
                variant="outline"
                onClick={() => recorder.record('resource_select', () => setPreview(!preview))}
              >
                查看派生GLB预览
              </Button>
              {preview && (
                <RoomPreview
                  modelOnly
                  modelUrl={`${base}/${job.job_id}/files/scene.glb`}
                  correctScanTransmission
                  failureHint="请查询CPU构建产物及SHA核验结果后重新获取。"
                />
              )}
            </>
          )}
        </div>
      )}
    </section>
  )
}
