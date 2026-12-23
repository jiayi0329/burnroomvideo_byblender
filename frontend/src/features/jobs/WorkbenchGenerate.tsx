import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useResources } from '@/features/resources/context'
import { controlledPayload, v15Payload, submitTest, SubmissionError } from './submission'
import { controlledDefaults, controlledRules, type ControlledParameters } from './controlled'
import { archivePreviousTask, verifyPreviousTask } from './workbenchSubmission'
import { recorder } from '@/lib/telemetry/operations'

export function WorkbenchGenerate({ profile, parameters, confirmed }: { profile: 'v15' | 'v15_controlled'; parameters: ControlledParameters; confirmed: boolean }) {
  const r = useResources(), navigate = useNavigate()
  const [dialog, setDialog] = useState<string>(), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const lock = useRef(false), controller = useRef<AbortController | undefined>(undefined)
  const dialogElement = useRef<HTMLDialogElement>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const payload = r.source ? profile === 'v15_controlled' ? controlledPayload(r.source, parameters) : v15Payload(r.source) : undefined
  const signature = JSON.stringify(payload) ?? ''
  useEffect(() => {
    const element = dialogElement.current
    if (dialog !== signature || !element) return
    if (typeof element.showModal === 'function') element.showModal()
    else element.setAttribute('open', '')
    return () => { if (typeof element.close === 'function' && element.open) element.close() }
  }, [dialog, signature])
  const reason = !confirmed ? '请先确认房间和参数。' : r.status !== 'connected' || r.stale ? '连接尚未恢复，请刷新连接。'
    : r.source?.room_id !== 'Room8' ? '当前仅支持已核验的Room8。'
      : profile === 'v15_controlled' ? !r.controlledEnabled ? '当前暂不可生成：自定义参数渲染服务尚未开放。' : ''
        : !r.v15Enabled ? '当前暂不可生成：视频生成服务尚未开放。' : ''
  async function prepare() {
    if (lock.current || reason || !payload) return
    lock.current = true; setBusy(true); setError('')
    const signal = new AbortController(); controller.current = signal
    try {
      await verifyPreviousTask(signal.signal)
      if (!signal.signal.aborted) setDialog(signature)
    } catch (e) { if (!signal.signal.aborted) setError(e instanceof Error ? e.message : '无法确认上次任务状态。') }
    finally { lock.current = false; if (!signal.signal.aborted) setBusy(false) }
  }
  async function generate() {
    if (lock.current || reason || !payload || dialog !== signature) return
    lock.current = true; setBusy(true); setError('')
    const signal = new AbortController(); controller.current = signal
    try {
      // Query again immediately before replacement; an old task ID alone never grants permission.
      const checked = await verifyPreviousTask(signal.signal)
      if (signal.signal.aborted) return
      archivePreviousTask(checked)
      const result = await submitTest({ key: crypto.randomUUID(), payload })
      if (!signal.signal.aborted) navigate(`/results?scene=${encodeURIComponent(result.payload.scene_code)}&job=${result.job_id}`)
    } catch (e) {
      if (!signal.signal.aborted) setError(e instanceof SubmissionError ? e.message : e instanceof Error ? e.message : '生成请求未确认，请查看原任务。')
    } finally { lock.current = false; if (!signal.signal.aborted) { setBusy(false); setDialog(undefined) } }
  }
  return <section className="workbench-generate" aria-label="生成视频">
    <h3>生成视频</h3>
    <p>{r.source?.room_id ?? '未选择房间'} · {profile === 'v15' ? '默认方案' : '自定义参数'} · 18秒 · 720p</p>
    <details><summary>查看本次参数</summary>{profile === 'v15' ? <p>使用默认火焰与黑烟方案。</p> : <dl>{controlledRules.map(([name, label]) => <div key={name}><dt>{label}</dt><dd>{parameters[name] ?? controlledDefaults[name]}</dd></div>)}</dl>}</details>
    {reason && <p role="status">{reason}</p>}
    <button disabled={busy || Boolean(reason)} onClick={() => void prepare()}>{busy ? '正在核对…' : '生成视频'}</button>
    {error && <p role="alert">{error}</p>}
    <Link to="/results">查看视频结果</Link>
    {dialog === signature && <dialog ref={dialogElement} aria-label="确认生成视频" className="generation-confirm" onCancel={event => { event.preventDefault(); if (!busy) setDialog(undefined) }}>
      <h3>确认生成新视频？</h3><p>将创建独立任务，保留已有视频。生成需要占用计算资源，历史同规格约78分钟，仅供参考。</p>
      <button disabled={busy} onClick={() => recorder.record('draft_change', () => setDialog(undefined))}>取消</button>
      <button disabled={busy || Boolean(reason)} onClick={() => void generate()}>确认生成</button>
    </dialog>}
  </section>
}
