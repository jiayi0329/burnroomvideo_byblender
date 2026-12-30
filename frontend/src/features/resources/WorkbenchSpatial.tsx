import { useEffect, useRef, useState } from 'react'
import { assetRequest, assetUrl, modelAsset, AssetRequestError, type ModelAsset } from './modelAssets'
import { SpatialConfiguration } from './SpatialConfiguration'
import { type BuildCapability } from './SceneBuild'
import { recorder } from '@/lib/telemetry/operations'

type Version = { version: string; triangle_count: number; created_at?: string }
type Build = { job_id: string; asset_id?: string; version?: string; mode?: string; state: string; phase?: string; technical_complete: boolean; error_code?: string; outputs?: { file: string; sha256: string; size_bytes: number }[] }
type Capability = { spatial_api_available?: boolean; spatial_context_api_available?: boolean; cpu_obj_processing_enabled?: boolean; scene_build?: BuildCapability }
type Snapshot = { asset: ModelAsset; capability: Capability; versions: Version[]; jobs: Build[] }
export type ScanPreviewSource = { objUrl: string; mtlUrl: string }
const states: Record<string, string> = {
  created: '等待处理', preparing: '正在构建房间模型', awaiting_visual_review: '技术处理完成，待人工检查',
  failed: '处理失败', interrupted: '处理已中断',
}

/** Read-only status loading is separate from explicitly opened, gated configuration actions. */
export function WorkbenchSpatial({ assetId, configured, onPreview, onSourcePreview }: { assetId: string; configured: boolean; onPreview?: (url?: string) => void; onSourcePreview?: (source?: ScanPreviewSource) => void }) {
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [revision, setRevision] = useState(0)
  const [editing, setEditing] = useState(false)
  const [previewError, setPreviewError] = useState('')
  const [previewing, setPreviewing] = useState(false)
  const [downloads, setDownloads] = useState<{ jobId: string; outputs: NonNullable<Build['outputs']> }>()
  const previewRequest = useRef<AbortController | undefined>(undefined)
  useEffect(() => {
    if (!configured) return
    const controller = new AbortController()
    let live = true
    onPreview?.()
    onSourcePreview?.()
    async function load() {
      setPreviewing(false); setPreviewError(''); setDownloads(undefined)
      setLoading(true); setError(''); setSnapshot(undefined)
      try {
        assetUrl(assetId)
        const options = { signal: controller.signal }
        const [record, capability] = await Promise.all([
          assetRequest<unknown>(`/api/model-assets/${assetId}`, options),
          assetRequest<Capability>('/api/model-assets/options', options),
        ])
        const asset = modelAsset(record)
        if (asset.asset_id !== assetId) throw Error('asset mismatch')
        const canRead = asset.kind === 'scan_zip' && asset.status === 'awaiting_spatial_configuration'
        const [versions, jobs] = await Promise.all([
          canRead && capability.spatial_api_available
            ? assetRequest<{ versions: Version[] }>(`/api/model-assets/${assetId}/spatial-versions`, options)
            : Promise.resolve({ versions: [] }),
          canRead && capability.scene_build?.api_available
            ? assetRequest<{ jobs: Build[] }>(`/api/model-assets/${assetId}/scene-builds`, options)
            : Promise.resolve({ jobs: [] }),
        ])
        if (!Array.isArray(versions.versions) || !Array.isArray(jobs.jobs) ||
          !versions.versions.every(v => /^spatial-[a-f0-9]{32}$/.test(v.version) && Number.isFinite(v.triangle_count)) ||
          !jobs.jobs.every(j => typeof j.job_id === 'string' && typeof j.state === 'string' && typeof j.technical_complete === 'boolean')) throw Error('contract')
        if (live) setSnapshot({ asset, capability, versions: versions.versions, jobs: jobs.jobs })
      } catch (e) {
        if (live && !controller.signal.aborted) setError(e instanceof AssetRequestError
          ? `读取失败：${e.code}；追踪编号：${e.traceId ?? '未提供'}` : '资产编号或处理记录格式无效，请检查当前资产。')
      } finally { if (live) setLoading(false) }
    }
    void load()
    return () => { live = false; controller.abort(); previewRequest.current?.abort(); onPreview?.(); onSourcePreview?.() }
  }, [assetId, configured, revision, onPreview, onSourcePreview])
  async function preview(job: Build) {
    previewRequest.current?.abort()
    const previewController = new AbortController()
    previewRequest.current = previewController
    setPreviewing(true); setPreviewError(''); setDownloads(undefined); onPreview?.(); onSourcePreview?.()
    try {
      if (!/^build-[a-f0-9]{32}$/.test(job.job_id) || job.asset_id !== assetId || job.mode !== 'room_derived') throw Error('binding')
      const report = await assetRequest<{ outputs: NonNullable<Build['outputs']> }>(`/api/model-assets/${assetId}/scene-builds/${job.job_id}/report`, { signal: previewController.signal })
      const expected = job.outputs?.find(f => f.file === 'scene.glb')
      const actual = report.outputs?.find(f => f.file === 'scene.glb')
      if (!expected || !actual || !/^[a-f0-9]{64}$/.test(actual.sha256) || !Number.isSafeInteger(actual.size_bytes) || actual.size_bytes <= 0 ||
        expected.sha256 !== actual.sha256 || expected.size_bytes !== actual.size_bytes) throw Error('output mismatch')
      const verified = report.outputs.filter(f => ['scene.glb', 'scene.blend'].includes(f.file))
      if (new Set(verified.map(f => f.file)).size !== verified.length || !verified.every(f => {
        const listed = job.outputs?.find(item => item.file === f.file)
        return /^[a-f0-9]{64}$/.test(f.sha256) && Number.isSafeInteger(f.size_bytes) && f.size_bytes > 0 && listed?.sha256 === f.sha256 && listed.size_bytes === f.size_bytes
      })) throw Error('output mismatch')
      if (!previewController.signal.aborted) recorder.record('resource_select', () => {
        setDownloads({ jobId: job.job_id, outputs: verified })
        onPreview?.(`/api/model-assets/${assetId}/scene-builds/${job.job_id}/files/scene.glb`)
      })
    } catch (e) {
      if (!previewController.signal.aborted) setPreviewError(e instanceof AssetRequestError ? `派生模型核验失败：${e.code}；追踪：${e.traceId ?? '未提供'}` : '任务归属或模型文件指纹不一致，禁止回填预览。')
    } finally { if (!previewController.signal.aborted) setPreviewing(false) }
  }
  const usable = snapshot?.asset.kind === 'scan_zip' && snapshot.asset.status === 'awaiting_spatial_configuration'
  const roomJobs = snapshot?.jobs.filter(j => j.mode !== 'static_scan') ?? []
  return <section className="workbench-spatial" aria-label="独立资产空间配置与处理状态">
    {!configured && <p role="status">资产服务尚未连接，无法读取空间配置与处理状态。</p>}
    <button disabled={!configured || loading} onClick={() => recorder.record('resource_refresh', () => setRevision(v => v + 1))}>刷新空间配置与处理状态</button>
    {loading && <p role="status">正在读取当前资产配置和已有任务…</p>}
    {error && <p role="alert">{error}</p>}
    {configured && snapshot && <>
      <p><strong>{snapshot.asset.filename}</strong></p>
      {usable && snapshot.asset.summary?.obj_path && snapshot.asset.summary.mtl_path && onSourcePreview && <button disabled={loading || previewing}
        onClick={() => recorder.record('resource_select', () => {
          onPreview?.(); onSourcePreview({ objUrl: assetUrl(assetId, snapshot.asset.summary!.obj_path), mtlUrl: assetUrl(assetId, snapshot.asset.summary!.mtl_path) })
        })}>查看原始扫描模型</button>}
      {!usable ? <p>该资产仅供预览或尚未通过文件校验，不能配置房间。</p> : <>
        <dl>
          <dt>空间配置</dt><dd>{snapshot.capability.spatial_api_available ? snapshot.versions.length ? `已保存${snapshot.versions.length}个空间版本` : '尚未保存房间边界' : '空间配置接口未就绪'}</dd>
          <dt>房间处理</dt><dd>{!snapshot.capability.scene_build?.api_available ? '处理状态接口未就绪' : roomJobs.length ? `已有${roomJobs.length}个房间构建任务` : '尚无房间构建任务'}</dd>
          <dt>火灾渲染</dt><dd>当前模型暂未配置渲染方案。</dd>
        </dl>
        {roomJobs.map(job => <article key={job.job_id} className="processing-result">
          <strong>{states[job.state] ?? '未知处理状态，请核查'}</strong>
          <p>任务：<code>{job.job_id}</code></p>
          {job.technical_complete && <p>技术完成不等于人工审核通过。</p>}
          {job.error_code && <p role="alert">错误编号：{job.error_code}</p>}
          {job.technical_complete && job.state === 'awaiting_visual_review' && <a href={`/api/model-assets/${assetId}/scene-builds/${encodeURIComponent(job.job_id)}/report`} download>下载处理报告</a>}
          {job.technical_complete && job.state === 'awaiting_visual_review' && onPreview && <button disabled={previewing || loading} onClick={() => void preview(job)}>在左侧查看房间模型</button>}
          {downloads?.jobId === job.job_id && downloads.outputs.map(output => <a key={output.file}
            href={`/api/model-assets/${assetId}/scene-builds/${job.job_id}/files/${output.file}`} download
            onClick={() => recorder.record('artifact_export')}>下载{output.file === 'scene.glb' ? 'GLB模型' : 'BLEND工程'}</a>)}
        </article>)}
        {snapshot.jobs.some(j => j.mode === 'static_scan') && <p className="muted">完整扫描构建另有记录，不作为房间裁切完成的依据。</p>}
        <details onToggle={e => setEditing(e.currentTarget.open)}><summary>编辑房间边界与工程高度</summary>
          <p>手动输入本资产边界，再核验工程高度与低位落点。当前接口仍要求起火参考点，不能自动识别地板或屋顶。</p>
          {editing && snapshot.capability.spatial_api_available && <SpatialConfiguration assetId={assetId}
            processingEnabled={snapshot.capability.cpu_obj_processing_enabled === true}
            contextAvailable={snapshot.capability.spatial_context_api_available === true}
            buildCapability={snapshot.capability.scene_build} />}
          {!snapshot.capability.spatial_api_available && <p>空间配置接口尚未就绪。</p>}
        </details>
      </>}
      {previewError && <p role="alert">{previewError}</p>}
    </>}
  </section>
}
