import { useEffect, useRef, useState } from 'react'
import { controlledDefaults, controlledRules, controlledParameters, type ControlledParameters } from '@/features/jobs/controlled'
import { WorkbenchGenerate } from '@/features/jobs/WorkbenchGenerate'
import { checkWorkbenchParameters } from '@/features/jobs/workbenchSubmission'
import { useResources } from '@/features/resources/context'
import { recorder } from '@/lib/telemetry/operations'

type Field = keyof typeof controlledDefaults
type Draft = Record<Field, string>
const initial = () => Object.fromEntries(Object.entries(controlledDefaults).map(([key, value]) => [key, String(value)])) as Draft
const labels: Record<Field, string> = { flame_height_scale: '火舌高度', fire_emission_scale: '火焰亮度', smoke_density_scale: '黑烟密度', spread_duration_s: '主要蔓延时长', exposure_ev: '画面曝光' }
function parseParameterDraft(draft: Draft): { parameters?: ControlledParameters; errors: Partial<Record<Field, string>> } {
  const errors: Partial<Record<Field, string>> = {}
  const values: Record<string, number> = {}
  for (const [name, , min, max, step] of controlledRules) {
    const value = Number(draft[name])
    if (!draft[name].trim() || !Number.isFinite(value) || value < min || value > max || Math.abs((value - min) / step - Math.round((value - min) / step)) > 1e-7)
      errors[name] = `请输入${min}—${max}之间的数值，步长${step}。`
    values[name] = value
  }
  return Object.keys(errors).length ? { errors } : { parameters: controlledParameters(values), errors }
}

/** One source-keyed draft shared by steps 2 and 3; only confirmed values may reach submission. */
export function WorkbenchParameters({ step, sourceConfirmed, onContinue, onReadyChange }: { step: number; sourceConfirmed: boolean; onContinue?: () => void; onReadyChange?: (ready: boolean) => void }) {
  const r = useResources()
  const [profile, setProfile] = useState<'v15' | 'v15_controlled'>('v15')
  const [draft, setDraft] = useState<Draft>(initial)
  const [accepted, setAccepted] = useState<string>()
  const [busy, setBusy] = useState(false), [message, setMessage] = useState('')
  const request = useRef<AbortController | undefined>(undefined), lock = useRef(false)
  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => { if (step !== 1) request.current?.abort() }, [step])
  const parsed = parseParameterDraft(draft)
  const signature = JSON.stringify([r.source, profile, profile === 'v15_controlled' ? parsed.parameters ?? draft : null])
  const confirmed = sourceConfirmed && accepted === signature && (profile === 'v15' || !!parsed.parameters)
  function change(name: Field, text: string) {
    recorder.record('draft_change', () => { setDraft(old => ({ ...old, [name]: text })); setAccepted(undefined); setMessage(''); onReadyChange?.(false) })
  }
  async function proceed() {
    if (lock.current || !sourceConfirmed || !r.source || r.stale || r.status !== 'connected' || (profile === 'v15_controlled' && (!parsed.parameters || !r.controlledAvailable))) return
    lock.current = true; setBusy(true); setMessage(''); setAccepted(undefined); onReadyChange?.(false)
    const controller = new AbortController(); request.current = controller
    try {
      if (profile === 'v15_controlled') await checkWorkbenchParameters(r.source, parsed.parameters!, controller.signal)
      if (!controller.signal.aborted) recorder.record('draft_change', () => { setAccepted(signature); onReadyChange?.(true); onContinue?.() })
    } catch { if (!controller.signal.aborted) setMessage('参数校验未完成，请检查连接后重试。未创建视频任务。') }
    finally { if (request.current === controller) { lock.current = false; setBusy(false) } }
  }
  if (step === 0) return null
  return <>
    {step === 1 && <>
      <label htmlFor="workbench-profile">渲染方案</label>
      <select id="workbench-profile" disabled={busy} value={profile} onChange={e => recorder.record('draft_change', () => { setProfile(e.target.value as typeof profile); setAccepted(undefined); setMessage(''); onReadyChange?.(false) })}>
        <option value="v15">V15固定预设</option><option value="v15_controlled">自定义火烟参数</option>
      </select>
      <p>起火参考沿用已核验22号区域；工程屋顶Z=1.85米，不代表实测层高。输出仍为18秒固定分镜。</p>
      <p>参数不会实时改变左侧扫描模型；只在新渲染任务中生效。</p>
      {profile === 'v15' ? <p>固定预设沿用已确认火焰与黑烟，不采用自定义草稿。</p> : <>
        {(['flame_height_scale', 'fire_emission_scale', 'smoke_density_scale', 'spread_duration_s', 'exposure_ev'] as Field[]).map(name => {
          const [, , min, max, increment] = controlledRules.find(rule => rule[0] === name)!
          const error = parsed.errors[name]
          const numeric = Number(draft[name])
          return <div className="workbench-parameter" key={name}>
            <label htmlFor={`parameter-${name}`}>{labels[name]}（{name === 'spread_duration_s' ? '秒' : name === 'exposure_ev' ? 'EV' : '倍'}）</label>
            <input id={`parameter-${name}`} disabled={busy} type="range" min={min} max={max} step={increment} value={Number.isFinite(numeric) && numeric >= min && numeric <= max ? numeric : controlledDefaults[name]} onChange={e => change(name, e.target.value)} />
            <input aria-label={`${labels[name]}数值`} disabled={busy} type="number" min={min} max={max} step={increment} value={draft[name]} aria-invalid={Boolean(error)} aria-describedby={`parameter-help-${name}`} onChange={e => change(name, e.target.value)} />
            <small id={`parameter-help-${name}`}>{error ?? `范围${min}—${max}，步长${increment}，默认${controlledDefaults[name]}`}</small>
          </div>
        })}
        <p className="muted">主要蔓延从第5秒开始；大火阶段到达时间为第{5 + (parsed.parameters?.spread_duration_s ?? controlledDefaults.spread_duration_s)}秒。这是人为演示节奏，不是物理预测。</p>
        <button disabled={busy} onClick={() => recorder.record('draft_reset', () => { setDraft(initial()); setAccepted(undefined); setMessage(''); onReadyChange?.(false) })}>恢复默认参数</button>
      </>}
      <button disabled={busy || !sourceConfirmed || (profile === 'v15_controlled' && (!parsed.parameters || !r.controlledAvailable))} onClick={() => void proceed()}>{busy ? '正在校验参数…' : '确认参数并继续'}</button>
      {profile === 'v15_controlled' && !r.controlledAvailable && <p role="status">自定义参数服务尚未就绪，暂不能继续。</p>}
      {message && <p role="alert">{message}</p>}
    </>}
    {step === 2 && <>
      <fieldset disabled aria-describedby="video-unavailable"><legend>镜头方式</legend>
        <label><input type="radio" name="video-camera" defaultChecked />多机位分镜（当前V15）</label>
        <label><input type="radio" name="video-camera" />固定镜头</label><label><input type="radio" name="video-camera" />跟踪镜头</label>
      </fieldset>
      <p id="video-unavailable" className="muted">镜头方式暂不可修改。当前使用已确认V15分镜。</p>
      <label htmlFor="video-cut">切镜时间（秒）</label><input id="video-cut" type="number" value={5} disabled />
      <label htmlFor="video-duration">自由时长（秒）</label><input id="video-duration" type="number" value={18} disabled />
      <label htmlFor="video-resolution">分辨率</label><select id="video-resolution" disabled><option>1280×720</option></select>
      <label htmlFor="video-fps">帧率</label><select id="video-fps" disabled><option>24 fps</option></select>
      <p>输出格式：MP4 · 432帧；5秒切换至总览，18秒结束展示。</p>
      {!confirmed && <p role="status">请返回火灾渲染参数步骤，确认当前方案与数值。</p>}
      <WorkbenchGenerate profile={profile} parameters={parsed.parameters ?? { ...controlledDefaults }} confirmed={confirmed} />
    </>}
  </>
}
