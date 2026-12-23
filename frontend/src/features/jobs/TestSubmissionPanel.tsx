import {
  controlledDefaults,
  controlledRules,
  controlledParameters,
  type ControlledParameters,
} from './controlled'
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useResources } from '@/features/resources/context'
import {
  testPayload,
  v15Payload,
  controlledPayload,
  restoreSubmission,
  submitTest,
  SubmissionError,
  type PendingSubmission,
  submissionSlot,
} from './submission'
import { Button } from '@/components/ui/button'
import { pendingDiagnostic } from './pendingDiagnostic'
import { recorder } from '@/lib/telemetry/operations'
export interface WorkbenchSubmission {
  profile: 'v15' | 'v15_controlled'
  parameters: ControlledParameters
  configurationConfirmed: boolean
  sourceConfirmed: boolean
}
export function TestSubmissionPanel({ workbench }: { workbench?: WorkbenchSubmission }) {
  const r = useResources(),
    navigate = useNavigate()
  const [camera, setCamera] = useState('overview'),
    [localProfile, setProfile] = useState<'r3' | 'v15' | 'v15_controlled'>('v15'),
    [confirmation, setConfirmation] = useState<string>(),
    [busy, setBusy] = useState(false),
    [pending, setPending] = useState<PendingSubmission | undefined>(restoreSubmission),
    [error, setError] = useState<SubmissionError>()
  const [localParameters, setParameters] = useState<ControlledParameters>({ ...controlledDefaults })
  const parameters = workbench?.parameters ?? localParameters
  const profile = workbench?.profile ?? localProfile
  const [checkedConfiguration, setCheckedConfiguration] = useState<string>()
  const [preflightMessage, setPreflightMessage] = useState('')
  const lock = useRef(false)
  const [diagnosticMessage, setDiagnosticMessage] = useState('')
  async function exportDiagnostic() {
    try {
      const record = await pendingDiagnostic()
      recorder.record('pending_export', () => {
        const url = URL.createObjectURL(
          new Blob([JSON.stringify(record, null, 2)], { type: 'application/json' }),
        )
        const link = document.createElement('a')
        link.href = url
        link.download = 'room8-pending-submission.json'
        link.click()
        setTimeout(() => URL.revokeObjectURL(url), 1000)
      })
      setDiagnosticMessage(
        record.record_state === 'valid'
          ? '已只读导出旧提交核对文件，未创建或重试任务，原键仍保留。'
          : record.record_state === 'missing'
            ? '诊断已导出：当前浏览器没有旧键记录，请核对原浏览器和原网址，勿新建任务。'
            : record.record_state === 'invalid_format'
              ? '诊断已导出：发现记录但格式无法识别，原数据已保留，请勿清除。'
              : '诊断已导出：浏览器限制了存储读取，请保留原数据。',
      )
    } catch {
      setDiagnosticMessage('旧提交记录无法导出，请保留浏览器原数据，不要清除或换键重发。')
    }
  }
  const uncertain = pending && !pending.job_id ? pending : undefined
  let storageBlocked = false
  try { storageBlocked = Boolean(workbench && localStorage.getItem(submissionSlot) && !pending) }
  catch { storageBlocked = Boolean(workbench) }
  const pendingMismatch = Boolean(workbench && uncertain && (uncertain.payload.style_preset !== workbench.profile ||
    (uncertain.payload.style_preset === 'v15_controlled' && JSON.stringify(controlledParameters(uncertain.payload.parameters)) !== JSON.stringify(controlledParameters(parameters)))))
  const workbenchReady = !workbench || (workbench.configurationConfirmed && workbench.sourceConfirmed && !storageBlocked && !pendingMismatch)
  const effectiveCamera = uncertain?.payload.camera_mode ?? camera
  const effectiveProfile = uncertain?.payload.style_preset ?? profile
  const effectiveParameters = uncertain?.payload.style_preset === 'v15_controlled'
    ? uncertain.payload.parameters : parameters
  const submissionSource = uncertain?.payload ?? r.source
  const confirmationKey = JSON.stringify([
    r.source?.scene_code,
    r.source?.room_id,
    r.source?.asset_version,
    r.source?.layout_version_id,
    effectiveProfile,
    effectiveProfile !== 'r3' ? 'storyboard' : effectiveCamera,
    effectiveProfile === 'v15_controlled'
      ? uncertain?.payload.style_preset === 'v15_controlled'
        ? uncertain.payload.parameters
        : parameters
      : null,
  ])
  const confirmed = confirmation === confirmationKey
  const sameSource =
    !uncertain ||
    (uncertain.payload.scene_code === r.source?.scene_code &&
      uncertain.payload.asset_version === r.source?.asset_version &&
      uncertain.payload.layout_version_id === r.source?.layout_version_id)
  const allowed =
    workbenchReady &&
    !(effectiveProfile !== 'r3' && pending?.job_id) &&
    sameSource &&
    r.status === 'connected' &&
    !r.stale &&
    (effectiveProfile === 'v15_controlled'
      ? r.controlledEnabled === true && checkedConfiguration === confirmationKey
      : effectiveProfile === 'v15'
        ? r.v15Enabled === true
        : r.submitEnabled &&
          r.renderEnabled &&
          r.allowedCameras.includes(effectiveCamera as 'overview' | 'closeup')) &&
    r.source?.room_id === 'Room8'
  const submissionReason = busy ? '正在等待当前请求结果，请勿重复点击。'
    : storageBlocked ? '浏览器存在无法识别的原提交记录，请保留原数据并核查，不能新建任务。'
      : pendingMismatch ? '原待核对提交与本次参数不一致；请查看原任务，不会替换参数或提交键。'
        : !workbenchReady ? '请先确认当前房间和本次参数；任何参数变化后需要重新确认。'
    : effectiveProfile !== 'r3' && pending?.job_id ? '已有任务记录，请查看原任务；不会新建第二个V15任务。'
      : r.status !== 'connected' ? '请先恢复页面顶部的真实服务连接。'
        : r.stale ? '当前来源为缓存数据，请先重新获取并核对资产版本。'
          : !sameSource ? '旧提交与当前资产版本不一致，请核对原任务和原来源，不要换键重发。'
            : r.source?.room_id !== 'Room8' ? '当前渲染入口仅支持已核验Room8，新上传模型尚不可提交。'
              : effectiveProfile === 'v15_controlled' && !r.controlledAvailable ? '当前服务未提供兼容的受控参数契约；请使用固定V15或等待接口就绪。'
                : effectiveProfile === 'v15_controlled' && checkedConfiguration !== confirmationKey ? '请先点击“核对实际配置（不渲染）”；参数变化后需重新核对。'
                  : !allowed ? '本方案的真实渲染提交窗口关闭；参数查看或配置核对不代表已经获准渲染。'
                    : !confirmed ? '配置已就绪，请核对下方摘要并勾选独立任务确认。'
                      : '配置和确认已就绪；点击后将提交一次独立GPU任务。'
  async function checkConfiguration() {
    if (!r.source || lock.current || !r.controlledAvailable || !workbenchReady || r.stale || r.status !== 'connected') return
    lock.current = true
    setBusy(true)
    setCheckedConfiguration(undefined)
    const key = confirmationKey
    const requestedParameters =
      uncertain?.payload.style_preset === 'v15_controlled'
        ? uncertain.payload.parameters
        : parameters
    try {
      const response = await fetch('/api/room-jobs/controlled-preflight', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...controlledPayload(r.source, requestedParameters),
          confirm_render: false,
        }),
        signal: AbortSignal.timeout(10000),
      })
      const result = await response.json()
      if (
        !response.ok ||
        result.scope !== 'configuration_only_not_asset_or_gpu_preflight' ||
        result.creates_task !== false ||
        JSON.stringify(controlledParameters(result.parameter_snapshot?.parameters)) !==
          JSON.stringify(controlledParameters(requestedParameters))
      )
        throw Error('配置核对失败，未创建任务')
      setCheckedConfiguration(key)
      setPreflightMessage(
        `配置已核对：黑烟倍率 ${requestedParameters.smoke_density_scale}，曝光 ${requestedParameters.exposure_ev} EV；火舌高度 ${requestedParameters.flame_height_scale ?? 1} 倍，火焰发光 ${requestedParameters.fire_emission_scale ?? 1} 倍，主要蔓延 ${requestedParameters.spread_duration_s ?? 7} 秒。尚未检查GPU和实际资产，提交仍需独立授权。`,
      )
    } catch {
      setPreflightMessage('配置核对失败或连接中断；未创建任务，请手动重新核对。')
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  async function submit() {
    if (lock.current || !allowed || !confirmed || !r.source) return
    lock.current = true
    setBusy(true)
    setError(undefined)
    try {
      if (workbench) {
        const raw = localStorage.getItem(submissionSlot), latest = restoreSubmission()
        if (raw && (!latest || latest.job_id || !pending || latest.key !== pending.key || JSON.stringify(latest.payload) !== JSON.stringify(pending.payload)))
          throw new SubmissionError('浏览器原提交记录已变化，请先核对原任务，未发送新请求。', true)
      }
      const request =
        pending && !pending.job_id
          ? pending
          : {
              key: crypto.randomUUID(),
              payload:
                effectiveProfile === 'v15_controlled'
                  ? controlledPayload(r.source, parameters)
                  : effectiveProfile === 'v15'
                    ? v15Payload(r.source)
                    : testPayload(r.source, camera),
            }
      setPending(request)
      const result = await submitTest(request)
      setPending(result)
      navigate(
        `/results?scene=${encodeURIComponent(result.payload.scene_code)}&job=${result.job_id}`,
      )
    } catch (e) {
      setError(
        e instanceof SubmissionError
          ? e
          : new SubmissionError('本地提交准备或存储失败，未确认结果，请检查原请求。', true),
      )
    } finally {
      setBusy(false)
      lock.current = false
    }
  }
  return (
    <section className="panel test-submission">
      <div className="panel-heading">
        <h2>受控渲染配置</h2>
        <span className="badge">{effectiveProfile === 'v15_controlled' ? '受控参数 · 独立实验' : '固定预设 · 不覆盖历史成果'}</span>
      </div>
      <div className="parameter-body">
        <details>
          <summary>旧提交记录只读核对</summary>
          <p className="tiny muted">
            仅导出当前浏览器保存的原键SHA和配置，不包含原键，不会创建、重试或清除任务。
          </p>
          <Button variant="outline" disabled={busy} onClick={exportDiagnostic}>
            导出旧提交核对文件
          </Button>
          {!pending && (
            <p className="tiny muted">
              当前浏览器未检测到有效旧提交记录，仍可导出诊断区分记录缺失或格式异常；这不代表服务器没有任务，请保留原数据。
            </p>
          )}
          {diagnosticMessage && (
            <p role="status" className="tiny muted">
              {diagnosticMessage}
            </p>
          )}
        </details>
        {!workbench && <label className="field">
          渲染方案
          <select
            aria-label="渲染方案"
            value={effectiveProfile}
            disabled={busy || Boolean(uncertain)}
            onChange={(e) => {
              setProfile(e.target.value as 'r3' | 'v15' | 'v15_controlled')
              setConfirmation(undefined)
              setCheckedConfiguration(undefined)
              setPreflightMessage('')
            }}
          >
            <option value="r3">R3 · 4秒测试档</option>
            <option value="v15_controlled">V15 · 自定义火烟（受控）</option>
            <option value="v15">V15 · 已确认18秒分镜</option>
          </select>
        </label>}
        <p className="tiny muted">
          {effectiveProfile === 'v15_controlled'
            ? '18秒 · 1280×720 · 24帧/秒 · 432帧。固定分镜，仅接受下方受控参数。'
            : effectiveProfile !== 'r3'
              ? '18秒 · 1280×720 · 24帧/秒 · 432帧。固定分镜：5秒切换至总览；不接受自由参数。'
              : '4秒 · 960×540 · 12帧/秒 · 48帧。起火点沿用冻结配置，不使用0–100演示滑块。'}
        </p>
        {effectiveProfile !== 'r3' && (
          <>
            <p className="tiny muted">
              {effectiveProfile === 'v15_controlled'
                ? `0–2秒初期烟雾 → 2–5秒局部火焰 → 5–${5 + (effectiveParameters.spread_duration_s ?? 7)}秒主要蔓延 → 后期持续大火。`
                : '0–2秒初期烟雾 → 2–5秒局部火焰 → 5–12秒连续蔓延 → 12–18秒持续大火。'}
            </p>
            <p className="tiny muted">
              基线
              room8-v15-18s-movie03；用户已确认历史效果，导师审核未记录。新任务需独立审核。屋顶Z=1.85米为工程假设。
            </p>
            <p className="tiny muted">
              本任务将占用GPU；历史同规格耗时约78分钟，仅作预算参考。{workbench ? '使用工作台已确认方案；不会修改固定V15基线。' : '演示滑块不参与提交。'}
            </p>
          </>
        )}
        {effectiveProfile === 'r3' && (
          <label className="field">
            测试机位
            <select
              aria-label="测试机位"
              value={effectiveCamera}
              disabled={busy || Boolean(pending && !pending.job_id)}
              onChange={(e) => {
                setCamera(e.target.value)
                setConfirmation(undefined)
              }}
            >
              {(r.allowedCameras ?? ['overview']).map((c) => (
                <option key={c} value={c}>
                  {c === 'overview' ? '总览' : '近景'}（{c}）
                </option>
              ))}
            </select>
          </label>
        )}
        {effectiveProfile === 'v15_controlled' && !workbench && (
          <fieldset disabled={busy || !r.controlledAvailable}>
            <legend>受控参数（独立实验，不改变固定V15）</legend>
            <p className="action-explanation">来源：{uncertain ? '原提交记录的锁定配置，不能换参数重发' : '当前受控表单'}。这里的数值只有在实际提交后才影响新任务，不会实时改变左侧模型或历史视频。</p>
            <p className="tiny muted">
              主要蔓延时长指第5秒后推进至大火阶段的时间，默认7秒；火舌高度不改变落点和水平范围，并受假设屋顶限制。配置核对不会创建任务，真实效果仍待样帧验证。
            </p>
            {controlledRules.map(([name, label, min, max, step]) => (
              <label className="field" key={name}>
                {label}：
                {uncertain?.payload.style_preset === 'v15_controlled'
                  ? uncertain.payload.parameters[name]
                  : parameters[name]}
                <input
                  aria-label={label}
                  type="range"
                  min={min}
                  max={max}
                  step={step}
                  disabled={Boolean(uncertain)}
                  value={
                    uncertain?.payload.style_preset === 'v15_controlled'
                      ? uncertain.payload.parameters[name]
                      : parameters[name]
                  }
                  onChange={(e) =>
                    recorder.record('draft_change', () => {
                      setParameters((p) => ({ ...p, [name]: Number(e.target.value) }))
                      setConfirmation(undefined)
                      setCheckedConfiguration(undefined)
                      setPreflightMessage('')
                    })
                  }
                />
                <small className="tiny muted">允许范围 {min}—{max} · 步长 {step} · 默认 {controlledDefaults[name]}</small>
              </label>
            ))}
            <Button
              variant="outline"
              disabled={Boolean(uncertain)}
              onClick={() =>
                recorder.record('draft_reset', () => {
                  setParameters({ ...controlledDefaults })
                  setConfirmation(undefined)
                  setCheckedConfiguration(undefined)
                  setPreflightMessage('')
                })
              }
            >
              重置受控参数
            </Button>
            <Button
              variant="outline"
              disabled={!r.source || r.stale || r.status !== 'connected'}
              onClick={() => void checkConfiguration()}
            >
              核对实际配置（不渲染）
            </Button>
          </fieldset>
        )}
        {effectiveProfile === 'v15_controlled' && workbench && <Button variant="outline"
          disabled={busy || !workbenchReady || !r.source || r.stale || r.status !== 'connected' || !r.controlledAvailable}
          onClick={() => void checkConfiguration()}>核对实际配置（不渲染）</Button>}
        {effectiveProfile === 'v15_controlled' && !r.controlledAvailable && (
          <p role="status">受控参数接口待部署；不会提交或模拟渲染结果。</p>
        )}
        {effectiveProfile === 'v15_controlled' && preflightMessage && (
          <p role="status">{preflightMessage.startsWith('配置已核对') && checkedConfiguration !== confirmationKey ? '参数或来源已变化，原配置核对已失效；请重新核对后再确认提交。' : preflightMessage}</p>
        )}
        <h3>本次提交摘要</h3>
        <dl className="data-list">
          <div><dt>参数来源</dt><dd>{uncertain ? '浏览器原待核对提交（复用原键）' : effectiveProfile === 'v15_controlled' ? workbench ? '工作台已确认参数' : '当前受控表单（非演示草稿）' : '冻结方案配置；不采用自定义参数'}</dd></div>
          <div><dt>输出规格</dt><dd>{effectiveProfile === 'r3' ? '4秒 · 960×540 · 12fps · 48帧' : '18秒 · 1280×720 · 24fps · 432帧'}</dd></div>
          <div><dt>镜头与时序</dt><dd>{effectiveProfile === 'r3' ? `测试机位：${effectiveCamera}` : `5秒切换至总览；${effectiveProfile === 'v15_controlled' ? 5 + (effectiveParameters.spread_duration_s ?? 7) : 12}秒进入后期持续燃烧，18秒结束展示`}</dd></div>
          {effectiveProfile === 'v15_controlled' && <div><dt>本次参数摘要</dt><dd>{controlledRules.map(([name, label]) => `${label} ${effectiveParameters[name] ?? controlledDefaults[name]}`).join('；')}</dd></div>}
          <div>
            <dt>场景/房间</dt>
            <dd>{submissionSource ? `${submissionSource.scene_code} / ${submissionSource.room_id}` : '未选择'}</dd>
          </div>
          <div>
            <dt>资产版本</dt>
            <dd>
              {pending && !pending.job_id
                ? pending.payload.asset_version
                : (r.source?.asset_version ?? '未选择')}
            </dd>
          </div>
        </dl>
        <p id="render-submit-reason" role="status" className="action-explanation">{submissionReason}</p>
        {effectiveProfile !== 'r3' && pending?.job_id && (
          <p role="status">
            本浏览器已有V15任务记录：{pending.job_id}。请查看原任务，本轮不再创建第二个任务。
          </p>
        )}
        {pending && !pending.job_id && (
          <p role="alert">
            存在原提交键。继续操作将复用其原配置和原键，可能确认既有任务，也可能首次创建；请先检查任务历史，不要换键重发。
          </p>
        )}
        <label className="confirmation">
          <input
            type="checkbox"
            checked={confirmed}
            disabled={!allowed || busy}
            aria-describedby="render-submit-reason"
            onChange={(e) => setConfirmation(e.target.checked ? confirmationKey : undefined)}
          />
          我已核对以上配置，确认提交一个独立
          {effectiveProfile !== 'r3' ? 'V15（18秒、432帧）' : '测试'}任务（原V1不覆盖）。
        </label>
        <Button aria-describedby="render-submit-reason" disabled={!allowed || !confirmed || busy} onClick={() => void submit()}>
          {busy
            ? '正在等待任务受理…'
            : pending && !pending.job_id
              ? '确认复用原键核对提交'
              : effectiveProfile === 'v15_controlled'
                ? '确认并提交受控参数V15渲染'
                : effectiveProfile === 'v15'
                  ? '确认并提交V15渲染'
                  : '确认并提交测试渲染'}
        </Button>
        {error && (
          <div role="alert">
            <p>{error.message}</p>
            <p>先查看已有任务及提交结果，保留本浏览器记录；不要清除原键或换键重发。这里只恢复查询，不自动重试GPU任务。</p>
            {error.traceId && <code>trace_id：{error.traceId}</code>}
            {error.requestId && <p>request_id：{error.requestId}</p>}
          </div>
        )}
        <p>
          <Link to="/results">查看已有任务及提交结果 →</Link>
        </p>
      </div>
    </section>
  )
}
