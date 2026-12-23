import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { assetRequest, assetUrl, AssetRequestError } from './modelAssets'
import { recorder } from '@/lib/telemetry/operations'

export function ProcessingTarget({ importId, version, configured }: { importId: string; version: string; configured: boolean }) {
  const [target, setTarget] = useState<{ state: string; asset_id: string | null; manifest_sha256?: string; registration_enabled?: boolean }>()
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const slot = `burnscape.processing.registration.${importId}`
  const [pending, setPending] = useState(() => {
    try { return Boolean(localStorage.getItem(slot)) } catch { return true }
  })
  const submission = useRef<AbortController | undefined>(undefined)
  useEffect(() => () => submission.current?.abort(), [])
  useEffect(() => {
    if (!configured) return
    const controller = new AbortController()
    async function load() {
      setTarget(undefined); setError('')
      try {
        if (!/^import-[a-f0-9]{32}$/.test(importId) || !/^scan-[a-f0-9]{32}$/.test(version)) throw Error('invalid')
        const data = await assetRequest<{ import_id: string; version_id?: string; manifest_sha256?: string; registration_enabled?: boolean; state: string; asset_id: string | null; creates_asset: boolean; render_enabled: boolean }>(`/api/vendor-cloud/v2/imports/${importId}/processing-target`, { signal: controller.signal })
        if (data.import_id !== importId || (data.state !== 'import_not_completed' && data.version_id !== version) ||
          data.creates_asset !== false || data.render_enabled !== false ||
          !['ready', 'registration_required', 'asset_not_ready', 'import_not_completed'].includes(data.state)) throw Error('mismatch')
        if (data.state === 'ready') assetUrl(data.asset_id ?? '')
        else if (data.asset_id !== null) throw Error('invalid')
        if (!controller.signal.aborted) {
          setTarget(data); setConfirmed(false)
          if (data.state === 'ready') {
            const raw = localStorage.getItem(slot)
            if (raw) {
              const old = JSON.parse(raw)
              if (old.version_id === version && old.manifest_sha256 === data.manifest_sha256 && localStorage.getItem(slot) === raw) {
                localStorage.setItem(slot + '.completed', raw)
                localStorage.removeItem(slot); setPending(false)
              }
            }
          }
        }
      } catch (e) {
        if (!controller.signal.aborted) setError(e instanceof AssetRequestError ? `处理资产查询暂不可用（${e.code}）；追踪：${e.traceId ?? '未提供'}` : '导入版本或绑定结果不一致，已停止。')
      }
    }
    void load()
    return () => controller.abort()
  }, [configured, importId, version, revision, slot])
  async function register() {
    if (busy || pending || !confirmed || !target?.registration_enabled || target.state !== 'registration_required' ||
      !/^[a-f0-9]{64}$/.test(target.manifest_sha256 ?? '')) return
    setBusy(true); setError(''); setConfirmed(false)
    const controller = new AbortController(); submission.current = controller
    try {
      if (localStorage.getItem(slot)) throw Error('pending')
      const record = { key: crypto.randomUUID(), version_id: version, manifest_sha256: target.manifest_sha256 }
      localStorage.setItem(slot, JSON.stringify(record)); setPending(true)
      const result = await assetRequest<{ import_id: string; version_id: string; manifest_sha256: string; asset_id: string; state: string; creates_render_task: boolean; render_enabled: boolean }>(`/api/vendor-cloud/v2/imports/${importId}/processing-target`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': record.key },
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(300000)]),
        body: JSON.stringify({ version_id: record.version_id, manifest_sha256: record.manifest_sha256, confirmed: true }),
      })
      if (controller.signal.aborted) return
      if (result.import_id !== importId || result.version_id !== version || result.manifest_sha256 !== record.manifest_sha256 ||
        result.state !== 'ready' || result.creates_render_task !== false || result.render_enabled !== false) throw Error('mismatch')
      assetUrl(result.asset_id)
      // Only a fresh GET verifies final registration and retires the original request.
      setRevision(v => v + 1)
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof AssetRequestError ? `登记结果未确认（${e.code}），请核对原登记；追踪：${e.traceId ?? '未提供'}` : '登记结果未确认，请保留原记录并核对，不要重复提交。')
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }
  return <section aria-label="导入资产绑定">
    <button disabled={!configured || busy} onClick={() => recorder.record('resource_refresh', () => setRevision(v => v + 1))}>核对处理资产</button>
    {!configured ? <p>请先连接资产服务。</p> : error ? <p role="alert">{error}</p> : !target ? <p role="status">正在核对导入版本与处理资产…</p>
      : target.state === 'ready' ? <><p>已找到同一导入版本的独立处理资产。</p><Link to={`/workbench?asset=${target.asset_id}`} onClick={() => recorder.record('navigate')}>打开该资产的空间配置</Link></>
        : <p role="status">{target.state === 'registration_required' ? '扫描文件已导入，但尚未登记为房间处理资产。当前查询不会复制文件或创建资产。'
          : target.state === 'import_not_completed' ? '导入任务尚未完成，不能进入房间处理。' : '绑定资产尚未通过校验，不能进入房间处理。'}</p>}
    {target?.state === 'registration_required' && <>
      <p>登记会核对现有文件并生成独立处理副本，不重新下载，不裁切、不渲染。</p>
      <label><input type="checkbox" checked={confirmed} disabled={busy || pending || !target.registration_enabled} onChange={e => recorder.record('draft_change', () => setConfirmed(e.target.checked))} />确认将此导入版本登记为可处理资产</label>
      <button disabled={busy || pending || !confirmed || !target.registration_enabled || !/^[a-f0-9]{64}$/.test(target.manifest_sha256 ?? '')} onClick={() => void register()}>确认登记处理资产</button>
      {!target.registration_enabled && <p>受控登记窗口尚未开放。</p>}
      {pending && <p role="status">保留了原登记请求。请先“核对处理资产”，不会自动重发或更换提交键。</p>}
    </>}
  </section>
}
