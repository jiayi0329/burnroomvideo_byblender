import { useEffect, useState } from 'react'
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
  const [scene, setScene] = useState('')
  const [history, setHistory] = useState<{ import_id: string; scene_code: string; created_at?: string; outcome?: string }[]>(() => {
    try { return JSON.parse(localStorage.getItem(slot + '.recent') ?? '[]').slice(0, 5) } catch { return [] }
  })
  const [files, setFiles] = useState<{ path: string; size_bytes: number; sha256?: string }[]>([])
  const [fileError, setFileError] = useState(false)
  const [diagnostic, setDiagnostic] = useState('')
  const [preview, setPreview] = useState<{ scene_code: string; name?: string; files: string[]; point_count: number; download_hosts?: string[] }>()
  const [receipt, setReceipt] = useState<Receipt>()
  const [busy, setBusy] = useState(false), [confirmed, setConfirmed] = useState(false), [message, setMessage] = useState('')
  const [pending, setPending] = useState(() => {
    try { return Boolean(localStorage.getItem(slot)) } catch { return true }
  })
  const readEnabled = configured && capability?.read_enabled === true
  const importEnabled = configured && capability?.import_enabled === true
  function fail(error: unknown) {
    setDiagnostic(error instanceof AssetRequestError
      ? `${messages[error.code] ?? '云端请求未完成；请保留原记录核对。'}（${error.code}）追踪：${error.traceId ?? '未提供'}；请求：${error.requestId ?? '未提供'}`
      : '未收到完整响应；原请求已保留，不自动重试。')
    setMessage(error instanceof AssetRequestError ? '云端请求未完成，请查看技术详情或联系管理员。' : '连接或本地记录异常，请查看已有进度，不要重复提交。')
  }
  useEffect(() => {
    let live = true
    if (!configured) return
    void assetRequest<Capability>('/api/vendor-cloud/options').then(value => { if (live) setCapability(value) })
      .catch(() => { if (live) setMessage('暂时无法连接云端服务，请稍后查询。') })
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
  function remember(value: { import_id: string; scene_code: string; created_at?: string; outcome?: string }) {
    setHistory(previous => {
      const next = (previous.some(x => x.import_id === value.import_id)
        ? previous.map(x => x.import_id === value.import_id ? { ...x, ...value } : x)
        : [value, ...previous]).slice(0, 5)
      localStorage.setItem(slot + '.recent', JSON.stringify(next))
      return next
    })
  }
  useEffect(() => {
    if (!receipt?.asset_id || receipt.outcome !== 'completed') return
    let live = true
    void assetRequest<{ cloud_files?: typeof files }>(`/api/model-assets/${receipt.asset_id}`)
      .then(value => { if (live) setFiles(value.cloud_files ?? []) })
      .catch(() => { if (live) setFileError(true) })
    return () => { live = false }
  }, [receipt])
  async function restore(id?: string) {
    setFiles([]); setFileError(false)
    await perform(async () => {
      const old = id ? { import_id: id } : JSON.parse(localStorage.getItem(slot) ?? 'null')
      if (!old || !/^import-[a-f0-9]{32}$/.test(old.import_id)) throw Error('Missing original request')
      const value = await assetRequest<Receipt>(`/api/vendor-cloud/imports/${old.import_id}`)
      setReceipt(value); remember({ ...value, scene_code: value.scene_code ?? scene })
      setMessage('已查询原导入记录，没有重新下载或创建资产。')
    })
  }
  async function submit() {
    if (!confirmed || !preview || preview.scene_code !== scene || pending || !importEnabled) return
    setFiles([]); setFileError(false)
    await perform(async () => {
      if (localStorage.getItem(slot)) throw Error('Original request exists')
      const key = crypto.randomUUID()
      const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key))
      const import_id = 'import-' + [...new Uint8Array(hash)].map(n => n.toString(16).padStart(2, '0')).join('').slice(0, 32)
      localStorage.setItem(slot, JSON.stringify({ key, import_id, scene_code: scene }))
      remember({ import_id, scene_code: scene, created_at: new Date().toISOString(), outcome: 'unconfirmed' })
      setPending(true); setConfirmed(false)
      const result = await assetRequest<Receipt>('/api/vendor-cloud/imports', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
        body: JSON.stringify({ scene_code: scene, confirmed: true }), signal: AbortSignal.timeout(240000),
      })
      setReceipt(result); remember({ ...result, scene_code: scene })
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
  const completed = receipt?.outcome === 'completed'
  return <section className="cloud-import-flow" aria-label="云端模型导入">
    <ol className="import-steps" aria-label="导入流程">{['输入场景码','查询确认','导入进度','文件检查结果'].map((label,index) => <li key={label} aria-current={(completed ? 3 : pending ? 2 : preview ? 1 : 0) === index ? 'step' : undefined}><span>{index+1}</span>{label}</li>)}</ol>
    <section className="panel import-main"><h2>输入场景码</h2><p className="panel-note">从四维看看获取模型、材质、纹理和扫描点位。</p>
      <div className="import-query"><label className="field">场景码<input value={scene} disabled={busy || pending} placeholder="例如 KK-Y1RwtQm8g89" onChange={e => {setScene(e.target.value.trim());setPreview(undefined);setConfirmed(false);setReceipt(undefined)}} /></label><Button disabled={busy || pending || !readEnabled || !/^[A-Za-z0-9_-]{1,96}$/.test(scene)} onClick={() => void query()}>查询场景</Button></div>
      {!readEnabled && <p className="panel-note">云端连接暂不可用，请联系管理员。</p>}
      {preview && !pending && <div className="import-confirm"><h3>{preview.name || '确认导入场景'}</h3><p>{preview.scene_code}</p><p>文件：{preview.files.join('、')} · 扫描点位 {preview.point_count} 个</p><label className="confirmation"><input type="checkbox" checked={confirmed} disabled={busy || !importEnabled} onChange={e => setConfirmed(e.target.checked)} />确认场景信息，导入到系统</label><Button disabled={busy || !confirmed || !importEnabled} onClick={() => void submit()}>确认导入</Button>{!importEnabled && <p className="panel-note">当前暂未开放导入，请联系管理员。</p>}</div>}
    </section>
    {(pending || receipt) && <section className="panel import-main" aria-label="导入进度"><h2>{completed ? '导入完成' : receipt?.outcome === 'failed' ? '导入失败' : busy ? '正在导入' : '导入结果待确认'}</h2><p>{receipt?.scene_code || scene}</p><progress aria-label="导入进度" {...(completed ? {value:1,max:1} : {})} /><p className="panel-note">{completed ? '下载及整体校验已完成。' : busy ? '正在获取与检查文件，请勿重复提交。' : '查看原有进度，不会重新下载。'}</p>{!completed && <><Button variant="outline" disabled={busy || !configured} onClick={() => void restore()}>查看导入进度</Button><p className="panel-note">当前服务尚未提供逐文件进度，不显示估算百分比。</p></>}</section>}
    {completed && <section className="panel import-main" aria-label="文件检查结果"><h2>文件检查结果</h2>{files.length ? <div className="import-table-wrap"><table className="import-files"><thead><tr><th>文件名</th><th>大小</th><th>状态</th></tr></thead><tbody>{files.map(file => <tr key={file.path}><td>{file.path}</td><td>{(file.size_bytes/1024).toFixed(1)} KB</td><td>已下载</td></tr>)}</tbody></table></div> : <p>{fileError ? '文件清单读取失败，请稍后查看此记录。' : '暂未取得逐文件清单。'}</p>}<p className="panel-note">整体校验通过；空间范围、单位及渲染适用性仍需后续确认。</p>{pending && <Button variant="outline" disabled={busy} onClick={() => void archiveCompleted()}>导入其他场景</Button>}</section>}
    {message && <div className="info-note" role="status">{message}</div>}
    <details className="panel import-history"><summary>最近导入记录（最多5次）</summary>{history.length ? <ul>{history.map(item => <li key={item.import_id}><div><strong>{item.scene_code || '历史场景'}</strong><small>{item.created_at ? new Date(item.created_at).toLocaleString() : '时间未记录'} · {item.outcome === 'completed' ? '已完成' : item.outcome === 'failed' ? '失败' : '待确认'}</small></div><Button variant="outline" disabled={busy || !configured} onClick={() => void restore(item.import_id)}>{item.outcome === 'completed' ? '查看结果' : '查看进度'}</Button></li>)}</ul> : <p>暂无导入记录</p>}{pending && !history.length && <Button variant="outline" disabled={busy} onClick={() => void restore()}>恢复已有导入记录</Button>}</details>
    <details className="import-technical"><summary>技术详情</summary>{diagnostic && <p>{diagnostic}</p>}<p>授权由后台管理，查询记录不会重新下载。</p>{receipt && <p>导入编号：{receipt.import_id} {receipt.error_code}</p>}{files.map(file => <p key={file.path}>{file.path}：{file.sha256 || '未提供SHA'}</p>)}</details>
  </section>
}
