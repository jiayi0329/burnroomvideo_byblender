import { lazy, Suspense, useCallback, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { PageHeading } from '@/components/PageHeading'
import { RoomPreview } from '@/features/room-preview/RoomPreview'
import { SpatialPanel } from '@/features/resources/SpatialPanel'
import type { Spatial } from '@/features/resources/SpatialPanel'
import { RoomPlan } from '@/features/room-preview/RoomPlan'
import { glbPoint } from '@/features/resources/contracts'
import { useResources } from '@/features/resources/context'
import { recorder } from '@/lib/telemetry/operations'
import { WorkbenchSpatial } from '@/features/resources/WorkbenchSpatial'
import type { ScanPreviewSource } from '@/features/resources/WorkbenchSpatial'
import { ProcessingTarget } from '@/features/resources/ProcessingTarget'
import { WorkbenchParameters } from '@/features/simulation/WorkbenchParameters'
import './workbench.css'

const steps = ['房间处理', '火灾渲染参数', '视频设置']
const ScanPreview = lazy(() => import('@/features/resources/ScanObjPreview'))

export function WorkbenchPage() {
  const r = useResources()
  const [query, setQuery] = useSearchParams()
  const step = Math.max(0, ['room', 'fire', 'video'].indexOf(query.get('step') ?? 'room'))
  const independent = query.has('asset') || query.has('scan_version')
  const model = independent ? undefined : r.assets.find(a => a.kind === 'room_glb' && a.uploaded)
  const sourceKey = independent ? JSON.stringify([query.get('asset'), query.get('scan_version')]) : JSON.stringify([r.source, model?.sha256])
  const [confirmedSource, setConfirmedSource] = useState<string>()
  const [spatialCheck, setSpatialCheck] = useState<{ source: string; ready: boolean }>()
  const [geometry, setGeometry] = useState<{ source: string; data: Spatial }>()
  const onVerified = useCallback((data: Spatial) => setGeometry({ source: sourceKey, data }), [sourceKey])
  const verifiedGeometry = geometry?.source === sourceKey ? geometry.data : undefined
  const previewPoints = useMemo(() => verifiedGeometry ? r.points.map(p => ({ id: String(p.device), position: glbPoint(p), selectable: false, ignition: p.device === verifiedGeometry.ignition.device })) : [], [r.points, verifiedGeometry])
  const [parameterReady, setParameterReady] = useState<{ source: string; ready: boolean }>()
  const onSpatialChecked = useCallback((ready: boolean) => {
    setSpatialCheck({ source: sourceKey, ready })
    if (!ready) { setConfirmedSource(undefined); setParameterReady(undefined); setGeometry(undefined) }
  }, [sourceKey])
  const onParameterReady = useCallback((ready: boolean) => setParameterReady({ source: sourceKey, ready }), [sourceKey])
  const [derived, setDerived] = useState<{ source: string; url: string }>()
  const [scan, setScan] = useState<{ source: string; model: ScanPreviewSource }>()
  const showDerived = useCallback((url?: string) => { setDerived(url ? { source: sourceKey, url } : undefined); if (url) setScan(undefined) }, [sourceKey])
  const showScan = useCallback((model?: ScanPreviewSource) => { setScan(model ? { source: sourceKey, model } : undefined); if (model) setDerived(undefined) }, [sourceKey])
  const roomReady = !!model && r.status === 'connected' && !r.stale && !independent && r.source?.room_id === 'Room8' && spatialCheck?.source === sourceKey && spatialCheck.ready
  const confirmed = roomReady && confirmedSource === sourceKey
  function navigate(index: number) {
    recorder.record('navigate', () => {
      const next = new URLSearchParams(query)
      next.set('step', ['room', 'fire', 'video'][index])
      setQuery(next)
    })
  }
  return <section className="workbench">
    <PageHeading number="02" title="火灾处理与渲染工作台" description="先确认房间，再核对火烟参数和视频设置。" />
    <nav className="workbench-steps" aria-label="工作台步骤">
      {steps.map((label, index) => <button key={label} aria-current={step === index ? 'step' : undefined}
        disabled={(index > 0 && !confirmed) || (index === 2 && !(parameterReady?.source === sourceKey && parameterReady.ready))} onClick={() => navigate(index)}>{index + 1}. {label}</button>)}
    </nav>
    <p className="workbench-source">{independent ? '独立资产：请先完成该资产的空间配置' : r.source ? `${r.source.scene_code} / ${r.source.room_id}` : '请先选择已登记房间'}</p>
    <div className="workbench-layout">
      <section className="workbench-view">
        {independent && scan?.source === sourceKey ? <Suspense fallback={<p role="status">正在加载扫描预览…</p>}><ScanPreview key={`${sourceKey}/${scan.model.objUrl}`} {...scan.model} /></Suspense>
          : <RoomPreview key={`${sourceKey}/${derived?.source === sourceKey ? derived.url : ''}`} modelOnly plan={<RoomPlan data={verifiedGeometry} />} points={previewPoints} modelUrl={independent ? derived?.source === sourceKey ? derived.url : undefined : model ? `/room-assets/${model.id}` : undefined} />}
      </section>
      <section className="panel workbench-settings" aria-label="当前步骤设置">
        <h2>{steps[step]}</h2>
        {step === 0 && <>
          {independent ? query.get('asset') ? <WorkbenchSpatial key={query.get('asset')} assetId={query.get('asset')!} configured={r.modelAssetsConfigured === true}
            onPreview={showDerived} onSourcePreview={showScan} />
            : query.get('import') ? <ProcessingTarget key={`${query.get('import')}/${query.get('scan_version')}`} importId={query.get('import')!} version={query.get('scan_version') ?? ''} configured={r.modelAssetsConfigured === true} />
              : <p role="status">当前扫描版本尚未绑定独立资产ID，请从场景导入结果选择处理资产；不会自动套用Room8。</p> : <>
          <label htmlFor="workbench-room">选择房间</label>
          <select id="workbench-room" disabled={independent || !r.sources.length} value={r.source ? r.sources.indexOf(r.source) : ''}
            onChange={e => recorder.record('resource_select', () => r.select(Number(e.target.value)))}>
            {!r.sources.length && <option value="">暂无可用房间</option>}
            {r.sources.map((s, i) => <option key={i} value={i}>{s.scene_code} / {s.room_id}</option>)}
          </select>
          {!model && <p>尚未取得当前房间模型。</p>}
          <SpatialPanel summary onChecked={onSpatialChecked} onVerified={onVerified} />
          <label className="workbench-check"><input type="checkbox" checked={confirmed} disabled={!roomReady}
            onChange={e => recorder.record('draft_change', () => setConfirmedSource(e.target.checked ? sourceKey : undefined))} />确认使用当前已登记房间</label>
          {!roomReady && <p role="status">请先完成空间检查，再确认当前房间。</p>}
          </>}
        </>}
        {step > 0 && !confirmed && <p role="status">请先返回房间处理，确认当前房间。后续设置仅显示固定预设参考，尚未绑定或提交。</p>}
        {!independent && <WorkbenchParameters key={sourceKey} step={step} sourceConfirmed={confirmed} onContinue={() => navigate(2)} onReadyChange={onParameterReady} />}
      </section>
    </div>
    <footer className="workbench-actions"><button disabled={step === 0} onClick={() => navigate(step - 1)}>上一步</button>
      <span>{step + 1} / 3 · {steps[step]}</span>
      {step === 0 && <button disabled={!confirmed} onClick={() => navigate(1)}>下一步</button>}</footer>
  </section>
}
