import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { assetRequest, AssetRequestError } from './modelAssets'
import { cloudBase as api, keyDigest, legacySlot, parseJob, pendingRecord, pendingSlot, terminalStates, validImportId } from './cloudImportV2'
import type { ImportJob, Pending } from './cloudImportV2'
import { Link } from 'react-router-dom'
import { recorder } from '@/lib/telemetry/operations'

type Capability = { schema_version: number; read_enabled: boolean; import_enabled: boolean }
type Summary = Pick<ImportJob,'import_id'|'scene_code'|'scene_name'|'state'|'created_at'>
const states: Record<string,string> = {queued:'等待导入',running:'正在导入',completed:'导入完成',failed:'导入失败',interrupted:'导入中断'}
const phases: Record<string,string> = {resolving:'获取文件信息',downloading:'下载文件',validating:'检查文件',persisting:'保存文件'}

export function CloudImport({configured=true}:{configured?:boolean}) {
  const [initial] = useState(pendingRecord)
  const [pending,setPending] = useState<Pending | undefined>(initial.pending)
  const [legacy,setLegacy] = useState(initial.legacy)
  const [cap,setCap] = useState<Capability>()
  const [localWrite,setLocalWrite] = useState(false)
  const [capRevision,setCapRevision] = useState(0)
  const [scene,setScene] = useState(initial.pending?.scene_code ?? '')
  const [preview,setPreview] = useState<{scene_code:string; name?:string; files:string[]; point_count:number}>()
  const [confirmed,setConfirmed] = useState(false)
  const [busy,setBusy] = useState(false)
  const [job,setJob] = useState<ImportJob>()
  const [selected,setSelected] = useState(initial.pending?.import_id)
  const [retry,setRetry] = useState(0)
  const [paused,setPaused] = useState(false)
  const [history,setHistory] = useState<Summary[]>([])
  const [historyVersion,setHistoryVersion] = useState(0)
  const [historyError,setHistoryError] = useState(false)
  const [message,setMessage] = useState('')
  const [diagnostic,setDiagnostic] = useState('')
  const readReady = configured && cap?.schema_version===2 && cap.read_enabled
  const blocked = Boolean(pending || legacy || initial.blocked)
  function fail(error:unknown) {
    setMessage('请求未完成，请查看已有进度，不要重复提交。')
    setDiagnostic(error instanceof AssetRequestError ? `${error.code} · 追踪 ${error.traceId ?? '未提供'} · 请求 ${error.requestId ?? '未提供'}` : '未收到有效响应，原提交记录已保留。')
  }
  useEffect(()=>{
    let live=true
    if (!configured) return
    void Promise.all([assetRequest<Capability>(api+'/options'),assetRequest<{cloud_import_enabled?:boolean}>('/local-service/status')])
      .then(([value,local])=>{if(live){setCap(value);setLocalWrite(local.cloud_import_enabled===true)}})
      .catch(()=>{if(live)setMessage('云端导入服务尚未就绪，请联系管理员。')})
    return ()=>{live=false}
  },[configured,capRevision])
  useEffect(()=>{
    if(!readReady)return
    const controller=new AbortController()
    void assetRequest<{imports:Summary[]}>(api+'/imports',{signal:controller.signal})
      .then(value=>{
        if(controller.signal.aborted)return
        if(!Array.isArray(value.imports) || value.imports.some(item=>!validImportId(item.import_id)))throw Error('Invalid history')
        setHistory(value.imports.slice(0,5));setHistoryError(false)
      }).catch(()=>{if(!controller.signal.aborted)setHistoryError(true)})
    return ()=>controller.abort()
  },[readReady,historyVersion])
  useEffect(()=>{
    if(!readReady || busy || (!selected && !pending))return
    const controller=new AbortController()
    let timer:ReturnType<typeof setTimeout> | undefined
    async function poll() {
      try {
        const recovering=!selected && Boolean(pending)
        const path=selected ? api+'/imports/'+selected : api+'/submissions/'+await keyDigest(pending!.key)
        const value=parseJob(await assetRequest(path,{signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}))
        if(controller.signal.aborted)return
        if((selected && value.import_id!==selected) || (recovering && value.scene_code!==pending!.scene_code))throw Error('Task differs')
        if(recovering){
          const stored=JSON.parse(localStorage.getItem(pendingSlot)??'null')
          if(stored?.key!==pending!.key)throw Error('Pending submission changed in another tab')
          const next={...pending!,import_id:value.import_id}
          localStorage.setItem(pendingSlot,JSON.stringify(next));setPending(next);setSelected(value.import_id)
        }
        setJob(value);setPaused(false)
        if(terminalStates.includes(value.state)){setHistoryVersion(n=>n+1);return}
        timer=setTimeout(()=>void poll(),document.hidden?10000:2000)
      }catch(error){if(!controller.signal.aborted){setPaused(true);fail(error)}}
    }
    void poll()
    return ()=>{controller.abort();if(timer)clearTimeout(timer)}
  },[readReady,selected,retry,pending,busy])
  async function query() {
    setBusy(true);setPreview(undefined);setConfirmed(false);setMessage('');setSelected(undefined);setJob(undefined);setPaused(false)
    try {
      const value=await assetRequest<{scene_code:string;files:string[];point_count:number}>(api+'/scenes/'+encodeURIComponent(scene))
      if(value.scene_code!==scene || !Array.isArray(value.files))throw Error('Scene differs')
      setPreview(value)
    }catch(error){fail(error)}finally{setBusy(false)}
  }
  async function submit() {
    if(blocked || busy || !confirmed || preview?.scene_code!==scene || !cap?.import_enabled || !localWrite)return
    setBusy(true);setConfirmed(false);setMessage('')
    try {
      if(localStorage.getItem(pendingSlot)||localStorage.getItem(legacySlot))throw Error('Original request exists')
      const next={key:crypto.randomUUID(),scene_code:scene}
      localStorage.setItem(pendingSlot,JSON.stringify(next));setPending(next)
      const value=await assetRequest<{import_id:string}>(api+'/imports',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':next.key},body:JSON.stringify({scene_code:scene,confirmed:true})})
      if(!validImportId(value.import_id))throw Error('Invalid task response')
      if(JSON.parse(localStorage.getItem(pendingSlot)??'null')?.key!==next.key)throw Error('Pending submission changed in another tab')
      const saved={...next,import_id:value.import_id}
      localStorage.setItem(pendingSlot,JSON.stringify(saved));setPending(saved);setSelected(value.import_id)
      setJob(undefined);setRetry(n=>n+1);setHistoryVersion(n=>n+1)
    }catch(error){setPaused(true);fail(error)}finally{setBusy(false)}
  }
  async function nextScene() {
    if(!pending?.import_id || pending.import_id!==job?.import_id || !terminalStates.includes(job.state))return
    setBusy(true)
    try {
      const verified=parseJob(await assetRequest(api+'/imports/'+pending.import_id))
      if(verified.import_id!==pending.import_id || !terminalStates.includes(verified.state))throw Error('Terminal result differs')
      const current=JSON.parse(localStorage.getItem(pendingSlot)??'null')
      if(current?.key!==pending.key || current?.import_id!==pending.import_id)throw Error('Pending submission changed in another tab')
      localStorage.setItem(pendingSlot+'.history.'+pending.import_id,JSON.stringify(pending))
      localStorage.removeItem(pendingSlot);setPending(undefined);setSelected(undefined);setJob(undefined);setPreview(undefined);setScene('');setMessage('');setHistoryVersion(n=>n+1)
    }catch(error){fail(error)}finally{setBusy(false)}
  }
  async function checkLegacy() {
    setBusy(true)
    try {
      const raw=localStorage.getItem(legacySlot)
      const old=JSON.parse(raw??'null')
      if(!validImportId(old?.import_id))throw Error('Legacy record invalid')
      const value=await assetRequest<{outcome:string;import_id:string}>('/api/vendor-cloud/imports/'+old.import_id)
      if(value.import_id!==old.import_id || value.outcome!=='completed')throw Error('Legacy result requires review')
      if(localStorage.getItem(legacySlot)!==raw)throw Error('Legacy record changed in another tab')
      localStorage.setItem(legacySlot+'.history.'+old.import_id,JSON.stringify(old));localStorage.removeItem(legacySlot);setLegacy(false)
      setMessage('旧版完成记录已保留，可以准备新的导入。')
    }catch(error){fail(error)}finally{setBusy(false)}
  }
  const terminal=job && terminalStates.includes(job.state)
  const completed=job?.state==='completed'
  const ratio=completed?1:job?.state==='running' && job.phase==='downloading'
    ? job.total_download_bytes ? job.downloaded_bytes/job.total_download_bytes : job.total_files ? job.completed_files/job.total_files : undefined
    : undefined
  const canContinue=pending?.import_id===job?.import_id && terminal
  return <section className="cloud-import-flow" aria-label="云端模型导入">
    <ol className="import-steps" aria-label="导入流程">{['输入场景码','查询确认','导入进度','文件检查结果'].map((label,i)=><li key={label} aria-current={(completed?3:blocked||job?2:preview?1:0)===i?'step':undefined}><span>{i+1}</span>{label}</li>)}</ol>
    <section className="panel import-main"><h2>输入场景码</h2><p className="panel-note">从四维看看导入模型、材质、纹理和扫描点位。</p>
      <div className="import-query"><label className="field">场景码<input placeholder="例如 KK-Y1RwtQm8g89" value={scene} disabled={busy||blocked} onChange={e=>{setScene(e.target.value.trim());setPreview(undefined);setConfirmed(false)}}/></label><Button disabled={busy||blocked||!readReady||!/^[A-Za-z0-9_-]{1,96}$/.test(scene)} onClick={()=>void query()}>查询场景</Button></div>
      {!readReady && <><p className="panel-note">云端导入服务尚未就绪，请联系管理员。</p><Button variant="outline" disabled={!configured||busy}
        onClick={()=>recorder.record('resource_refresh',()=>{setCap(undefined);setLocalWrite(false);setCapRevision(n=>n+1)})}>重新连接导入服务</Button></>}
      {preview && !blocked && <div className="import-confirm"><h3>{preview.name||'确认导入场景'}</h3><p>{preview.scene_code}</p><p>文件：{preview.files.join('、')} · 扫描点位 {preview.point_count} 个</p><label className="confirmation"><input type="checkbox" checked={confirmed} disabled={busy||!cap?.import_enabled||!localWrite} onChange={e=>setConfirmed(e.target.checked)}/>确认场景信息，导入到系统</label><Button disabled={busy||!confirmed||!cap?.import_enabled||!localWrite} onClick={()=>void submit()}>确认导入</Button>{(!cap?.import_enabled||!localWrite)&&<p>当前暂未开放导入。</p>}</div>}
    </section>
    {(pending||job) && <section className="panel import-main" aria-label="导入进度"><h2>{job?states[job.state]:'导入结果待确认'}</h2><p>{job?.scene_name||job?.scene_code||pending?.scene_code}</p>
      <p>{job?.state==='running'?phases[job.phase??'']:job?states[job.state]:'正在核对原提交'}{job?.total_files!==null && job?.total_files!==undefined?` · ${job.completed_files}／${job.total_files}`:''}</p>
      <progress aria-label="导入进度" aria-valuetext={paused?'连接中断，进度待核对':terminal?states[job!.state]:undefined} {...(ratio!==undefined?{value:ratio,max:1}:terminal||paused?{value:0,max:1}:{})}/>
      <div className="import-current-file" role="status">{job?.current_file?<span key={job.current_file}>{job.current_file}</span>:paused?'连接中断，请查看原任务':completed?'文件已校验并保存':terminal?'任务已停止，不会自动重试':'正在等待任务状态'}</div>
      {paused&&<p>自动刷新已暂停，不会重新提交下载。</p>}
      <Button variant="outline" disabled={busy||!readReady} onClick={()=>{setSelected(pending?.import_id??selected);setRetry(n=>n+1)}}>查看导入进度</Button>
      {canContinue&&<Button variant="outline" disabled={busy} onClick={()=>void nextScene()}>导入其他场景</Button>}
    </section>}
    {job?.files.length ? <section className="panel import-main" aria-label="文件检查结果"><h2>文件检查结果</h2><div className="import-table-wrap"><table className="import-files"><thead><tr><th>文件名</th><th>大小</th><th>下载</th><th>检查</th><th>存储</th></tr></thead><tbody>{job.files.map(file=><tr key={file.relative_path}><td>{file.relative_path}</td><td>{file.size_bytes===null?'待确认':`${(file.size_bytes/1024).toFixed(1)} KB`}</td><td>{file.download_status==='completed'?'已完成':file.download_status==='failed'?'失败':'等待中'}</td><td>{file.validation_status==='passed'?'通过':file.validation_status==='failed'?'失败':'待检查'}</td><td>{file.storage_status==='verified'?'已核验':file.storage_status==='failed'?'失败':'待保存'}</td></tr>)}</tbody></table></div><p className="panel-note">文件完整不代表空间单位及渲染适用性已确认。</p></section>:completed?<p>暂未取得文件清单，请重新查询原任务。</p>:null}
    {completed && job?.result && /^scan-[a-f0-9]{32}$/.test(job.result.version_id) && <section className="panel import-main import-next"><h2>文件已就绪</h2><Link className="ui-button button-primary" to={`/workbench?import=${encodeURIComponent(job.import_id)}&scan_version=${encodeURIComponent(job.result.version_id)}`} onClick={() => recorder.record('navigate')}>下一步：进入处理与渲染工作台 →</Link></section>}
    {message&&<div role="status" className="info-note">{message}</div>}
    <details className="panel import-history"><summary>最近导入记录（最多5次）</summary><Button variant="outline" disabled={busy||!readReady} onClick={()=>recorder.record('resource_refresh',()=>setHistoryVersion(n=>n+1))}>刷新最近记录</Button>{historyError?<p>记录暂不可用，请点击刷新最近记录。</p>:history.length?<ul>{history.map(item=><li key={item.import_id}><div><strong>{item.scene_name||item.scene_code}</strong><small>{item.created_at?new Date(item.created_at).toLocaleString():'时间未提供'} · {states[item.state]||'待核对'}</small></div><Button variant="outline" disabled={busy||!readReady} onClick={()=>recorder.record('resource_select',()=>{setJob(undefined);setSelected(item.import_id);setRetry(n=>n+1)})}>{terminalStates.includes(item.state)?'查看结果':'查看进度'}</Button></li>)}</ul>:<p>{readReady?'暂无导入记录':'连接后可查看导入记录'}</p>}</details>
    <details className="import-technical"><summary>技术详情</summary>{diagnostic&&<p>{diagnostic}</p>}{job&&<p>导入编号：{job.import_id} {job.error_code}</p>}{job?.files.map(file=><p key={file.relative_path}>{file.relative_path}：{file.sha256||'SHA待确认'}</p>)}{legacy&&<><p>旧版导入记录尚未核对，新提交暂时锁定。</p><Button disabled={busy} onClick={()=>void checkLegacy()}>核对旧版记录</Button></>}{initial.blocked&&<p>本地提交记录无法读取，请保留浏览器数据并联系管理员。</p>}</details>
  </section>
}
