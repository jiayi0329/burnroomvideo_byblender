import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { assetRequest, AssetRequestError } from './modelAssets'

type Capability = { credential_configured: boolean; read_enabled: boolean; import_enabled: boolean; download_hosts_configured: boolean }
type Receipt = { import_id: string; scene_code: string; outcome: string; asset_id?: string; error_code?: string }
const slot = 'burnscape.vendor-cloud.pending.v1'
const messages: Record<string, string> = {
  vendor_read_disabled: '后端授权或云端查询开关尚未配置。',
  vendor_import_disabled: '云端导入窗口尚未开启，或下载域名尚未核验。',
  vendor_download_host_rejected: '下载域名未获允许，已停止；请核对厂商实际下载域名。',
  vendor_scan_inputs_incomplete: '厂商未返回完整OBJ、MTL和纹理，不能进入扫描处理。',
  vendor_import_already_attempted: '此导入已尝试，请查询原请求，不要换键重发。',
  vendor_resource_busy: '存在资源冲突，导入已停止，请查询原请求。',
}

export function CloudImport({ configured = true }: { configured?: boolean }) {
  const [capability, setCapability] = useState<Capability>()
  const [scene, setScene] = useState(''), [page, setPage] = useState(1)
  const [rows, setRows] = useState<{ scene_code: string; name: string }[]>([])
  const [preview, setPreview] = useState<{ scene_code: string; files: string[]; point_count: number; download_hosts?: string[] }>()
  const [receipt, setReceipt] = useState<Receipt>()
  const [busy, setBusy] = useState(false), [confirmed, setConfirmed] = useState(false), [message, setMessage] = useState('')
  const [pending, setPending] = useState(() => {
    try { return Boolean(localStorage.getItem(slot)) } catch { return true }
  })
  const readEnabled = configured && capability?.read_enabled === true
  const importEnabled = configured && capability?.import_enabled === true
  function fail(error: unknown) {
    setMessage(error instanceof AssetRequestError
      ? `${messages[error.code] ?? '云端请求未完成；请保留原记录核对。'}（${error.code}）追踪：${error.traceId ?? '未提供'}；请求：${error.requestId ?? '未提供'}`
      : '连接或本地记录异常，请保留原请求，不自动重试。')
  }
  useEffect(() => {
    let live = true
    if (!configured) return
    void assetRequest<Capability>('/api/vendor-cloud/options').then(value => { if (live) setCapability(value) })
      .catch(() => { if (live) setMessage('云端接口尚未连接或部署；原ZIP／GLB导入不受影响。') })
    return () => { live = false }
  }, [configured])
  async function perform(action: () => Promise<void>) {
    setBusy(true); setMessage('')
    try { await action() } catch (error) { fail(error) } finally { setBusy(false) }
  }
  async function query() {
    setPreview(undefined); setConfirmed(false)
    await perform(async () => setPreview(await assetRequest(`/api/vendor-cloud/scenes/${encodeURIComponent(scene)}`)))
  }
  async function restore() {
    await perform(async () => {
      const old = JSON.parse(localStorage.getItem(slot) ?? 'null')
      if (!old || !/^import-[a-f0-9]{32}$/.test(old.import_id)) throw Error('Missing original request')
      setReceipt(await assetRequest(`/api/vendor-cloud/imports/${old.import_id}`))
      setMessage('已查询原导入记录，没有重新下载或创建资产。')
    })
  }
  async function submit() {
    if (!confirmed || !preview || preview.scene_code !== scene || pending || !importEnabled) return
    await perform(async () => {
      if (localStorage.getItem(slot)) throw Error('Original request exists')
      const key = crypto.randomUUID()
      const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key))
      const import_id = 'import-' + [...new Uint8Array(hash)].map(n => n.toString(16).padStart(2, '0')).join('').slice(0, 32)
      localStorage.setItem(slot, JSON.stringify({ key, import_id, scene_code: scene }))
      setPending(true); setConfirmed(false)
      setReceipt(await assetRequest('/api/vendor-cloud/imports', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
        body: JSON.stringify({ scene_code: scene, confirmed: true }), signal: AbortSignal.timeout(240000),
      }))
      setMessage('云端扫描已导入并校验；仍需独立配置空间，不会自动渲染。')
    })
  }
  async function archiveCompleted() {
    await perform(async () => {
      const raw = localStorage.getItem(slot), old = JSON.parse(raw ?? 'null')
      if (!old || !receipt || receipt.outcome !== 'completed' || old.import_id !== receipt.import_id) throw Error('Original record differs')
      const verified = await assetRequest<Receipt>(`/api/vendor-cloud/imports/${old.import_id}`)
      if (verified.outcome !== 'completed' || verified.import_id !== old.import_id || verified.asset_id !== receipt.asset_id) throw Error('Completion not verified')
      const history = slot + '.history.' + old.import_id
      if (localStorage.getItem(history) && localStorage.getItem(history) !== raw) throw Error('Archived record differs')
      localStorage.setItem(history, raw!)
      localStorage.removeItem(slot)
      setPending(false); setScene(''); setPreview(undefined); setConfirmed(false); setReceipt(undefined)
      setMessage('已保留原完成请求，可选择另一场景；没有自动导入。')
    })
  }
  return <section id="cloud-import" className="panel cloud-import" aria-label="厂商云端导入">
    <div className="panel-heading"><h2>从四维看看云端导入</h2></div>
    <div className="panel-body">
      <p>输入场景码 sceneCode，服务器直接获取模型与点位；无需先下载到电脑。带看roomId不是场景码。</p>
      <p>授权码仅由后端配置；网页不接收或展示授权码。</p>
      <p>{capability ? !capability.credential_configured ? '后端授权码未配置。' : !capability.read_enabled ? '云端查询窗口关闭。' : '云端查询已就绪。' : '云端接口未就绪。'}</p>
      <div className="download-actions">
        <Button variant="outline" disabled={busy || !readEnabled} onClick={() => void perform(async () => {
          const result = await assetRequest<{ scenes: typeof rows }>(`/api/vendor-cloud/scenes/page/${page}`)
          setRows(result.scenes)
        })}>查询云端场景</Button>
        <label>场景列表页码<input type="number" min="1" max="10000" value={page} disabled={busy}
          onChange={e => setPage(Math.max(1, Math.min(10000, Number(e.target.value) || 1)))} /></label>
      </div>
      {rows.map(row => <Button key={row.scene_code} variant="outline" disabled={busy || pending} onClick={() => {
        setScene(row.scene_code); setPreview(undefined); setConfirmed(false)
      }}>{row.name} · {row.scene_code}</Button>)}
      <label>厂商场景码 sceneCode<input value={scene} disabled={busy || pending} onChange={e => {
        setScene(e.target.value); setPreview(undefined); setConfirmed(false)
      }} placeholder="输入场景码，不是Room8等本地房间名" /></label>
      <Button variant="outline" disabled={busy || !readEnabled || !/^[A-Za-z0-9_-]{1,96}$/.test(scene)} onClick={() => void query()}>核对云端模型与点位</Button>
      {preview && <p>场景 {preview.scene_code} · 文件：{preview.files.join('、')} · 点位 {preview.point_count} 个。未登记为新资产。</p>}
      {preview?.download_hosts?.length ? <p>下载来源：{preview.download_hosts.join('、')}。导入前需核对来源许可。</p> : null}
      <label className="confirmation"><input type="checkbox" checked={confirmed}
        disabled={busy || pending || !preview || !importEnabled} onChange={e => setConfirmed(e.target.checked)} />
        确认导入此场景到独立扫描资产，不覆盖历史模型、不启动渲染</label>
      <Button variant="outline" disabled={busy || pending || !confirmed || !preview || !importEnabled} onClick={() => void submit()}>确认云端导入</Button>
      {busy && <p role="status">正在处理当前请求，请勿重复提交。文件获取不代表正在渲染。</p>}
      {!importEnabled && <p>导入提交尚未启用；需后端授权、下载域名及双侧导入窗口就绪。</p>}
      {pending && <><p>浏览器保留原导入记录，不能换键再次导入。请先查询原请求。</p><Button variant="outline" disabled={busy} onClick={() => void restore()}>查询原云端导入</Button></>}
      {message && <p role="status">{message}</p>}
      {receipt && <div className="processing-result"><code>{receipt.import_id}</code><p>原请求结果：{({completed:'已导入并校验',failed:'失败，保留原记录',unconfirmed:'结果待核对，禁止重试'} as Record<string,string>)[receipt.outcome] ?? '未知结果，需核查'}</p>
        {receipt.error_code && <code>{receipt.error_code}</code>}
        {receipt.asset_id && receipt.outcome === 'completed' && <Link to={`/processing?asset=${receipt.asset_id}`}>进入该扫描资产空间配置</Link>}
        {pending && receipt.outcome === 'completed' && <Button variant="outline" disabled={busy || !configured} onClick={() => void archiveCompleted()}>保留完成记录并准备下一次导入</Button>}
      </div>}
    </div>
  </section>
}
