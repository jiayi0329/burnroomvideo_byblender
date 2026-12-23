import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { PageHeading } from '@/components/PageHeading'
import { RoomPreview } from '@/features/room-preview/RoomPreview'
import { SpatialPanel } from '@/features/resources/SpatialPanel'
import { useResources } from '@/features/resources/context'
import { recorder } from '@/lib/telemetry/operations'
import { WorkbenchSpatial } from '@/features/resources/WorkbenchSpatial'
import { ProcessingTarget } from '@/features/resources/ProcessingTarget'
import './workbench.css'

const steps = ['房间处理', '火灾渲染参数', '视频设置']

export function WorkbenchPage() {
  const r = useResources()
  const [query, setQuery] = useSearchParams()
  const step = Math.max(0, ['room', 'fire', 'video'].indexOf(query.get('step') ?? 'room'))
  const independent = query.has('asset') || query.has('scan_version')
  const model = independent ? undefined : r.assets.find(a => a.kind === 'room_glb' && a.uploaded)
  const sourceKey = independent ? JSON.stringify([query.get('asset'), query.get('scan_version')]) : JSON.stringify([r.source, model?.sha256])
  const [confirmedSource, setConfirmedSource] = useState<string>()
  const [showEvidence, setShowEvidence] = useState(false)
  const [derived, setDerived] = useState<{ source: string; url: string }>()
  const showDerived = useCallback((url?: string) => setDerived(url ? { source: sourceKey, url } : undefined), [sourceKey])
  const roomReady = !!model && r.status === 'connected' && !r.stale && !independent && r.source?.room_id === 'Room8'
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
        disabled={index > 0 && !confirmed} onClick={() => navigate(index)}>{index + 1}. {label}</button>)}
    </nav>
    <div className="workbench-layout">
      <section className="workbench-view">
        <p>{independent ? '独立资产：请先完成该资产的空间配置' : r.source ? `${r.source.scene_code} / ${r.source.room_id}` : '请先选择已登记房间'}</p>
        <RoomPreview key={`${sourceKey}/${derived?.source === sourceKey ? derived.url : ''}`} modelOnly modelUrl={independent ? derived?.source === sourceKey ? derived.url : undefined : model ? `/room-assets/${model.id}` : undefined} />
        {independent && derived?.source === sourceKey && <p>当前显示本资产已校验的房间派生模型；人工审核与渲染适配尚未完成。</p>}
        <p className="muted">此处查看扫描模型；浏览器视角不会改变成片机位，火烟不在浏览器中实时模拟。</p>
      </section>
      <section className="panel workbench-settings" aria-label="当前步骤设置">
        <h2>{steps[step]}</h2>
        {step === 0 && <>
          {independent ? query.get('asset') ? <WorkbenchSpatial key={query.get('asset')} assetId={query.get('asset')!} configured={r.modelAssetsConfigured === true}
            onPreview={showDerived} />
            : query.get('import') ? <ProcessingTarget key={`${query.get('import')}/${query.get('scan_version')}`} importId={query.get('import')!} version={query.get('scan_version') ?? ''} configured={r.modelAssetsConfigured === true} />
              : <p role="status">当前扫描版本尚未绑定独立资产ID，请从场景导入结果选择处理资产；不会自动套用Room8。</p> : <>
          <label htmlFor="workbench-room">选择房间</label>
          <select id="workbench-room" disabled={independent || !r.sources.length} value={r.source ? r.sources.indexOf(r.source) : ''}
            onChange={e => recorder.record('resource_select', () => r.select(Number(e.target.value)))}>
            {!r.sources.length && <option value="">暂无可用房间</option>}
            {r.sources.map((s, i) => <option key={i} value={i}>{s.scene_code} / {s.room_id}</option>)}
          </select>
          <p>已登记房间可复用现有模型，无需重复裁切。</p>
          <dl aria-label="房间处理状态"><dt>房间模型</dt><dd>{model ? '已有登记GLB，可复用' : '尚未读取房间模型'}</dd>
            <dt>当前连接</dt><dd>{r.status === 'connected' && !r.stale ? '已连接，当前目录读取成功' : '连接未确认，不能确认房间'}</dd>
            <dt>空间配置</dt><dd>沿用历史房间配置；详细边界与参考地面见高级核验信息。</dd>
          </dl>
          <button disabled aria-describedby="spatial-unavailable">一键空间检测</button>
          <p id="spatial-unavailable" className="muted">自动识别地板、顶面及房间边界尚未开放；历史核验可在下方查看。</p>
          <label className="workbench-check"><input type="checkbox" checked={confirmed} disabled={!roomReady}
            onChange={e => recorder.record('draft_change', () => setConfirmedSource(e.target.checked ? sourceKey : undefined))} />确认使用当前已登记房间</label>
          {!roomReady && <p role="status">需先恢复连接并加载当前房间模型，独立资产不能套用Room8配置。</p>}
          <details onToggle={e => setShowEvidence(e.currentTarget.open)}><summary>高级核验信息</summary>
            {!independent && showEvidence && <SpatialPanel />}
            <p>自动实测净高：未提供核验结果。工程屋顶不代表真实测量层高。</p>
            <p>资产版本：{independent ? '独立资产待核对' : r.source?.asset_version ?? '未选择'}</p>
          </details>
          </>}
          <Link to="/scenes">返回场景导入</Link>
        </>}
        {step > 0 && !confirmed && <p role="status">请先返回房间处理，确认当前房间。后续设置仅显示固定预设参考，尚未绑定或提交。</p>}
        {step === 1 && !independent && <>
          <span className="badge">V15 · 已确认18秒分镜</span>
          <p>本轮沿用固定预设，新的参数试验暂缓。</p>
          <dl>
            <dt>起火参考</dt><dd>历史22号区域；底座沿用已核验配置，不使用扫描相机高度。</dd>
            <dt>火势发展</dt><dd>0—2秒初期烟雾；2—5秒局部火焰；5—12秒连续蔓延；12—18秒持续大火。</dd>
            <dt>火焰与黑烟</dt><dd>保留已确认V15视觉方案，不改材质。</dd>
            <dt>屋顶</dt><dd>Z=1.85米，仅为工程假设。</dd>
          </dl>
          <p className="muted">自定义参数与后端配置核对将在后续接入，不提供无效演示滑块。</p>
        </>}
        {step === 2 && !independent && <>
          <fieldset disabled aria-describedby="video-unavailable"><legend>镜头方式</legend>
            <label><input type="radio" name="video-camera" defaultChecked />多机位分镜（当前V15）</label>
            <label><input type="radio" name="video-camera" />固定镜头</label>
            <label><input type="radio" name="video-camera" />跟踪镜头</label>
          </fieldset>
          <p id="video-unavailable" className="muted">镜头方式暂不可修改。当前使用已确认V15分镜。</p>
          <label htmlFor="video-cut">切镜时间（秒）</label><input id="video-cut" type="number" value={5} disabled />
          <label htmlFor="video-duration">自由时长（秒）</label><input id="video-duration" type="number" value={18} disabled />
          <p className="muted">切镜与自由时长暂未开放：5秒从起火近景切至外部总览，18秒结束展示。</p>
          <label htmlFor="video-resolution">分辨率</label><select id="video-resolution" disabled><option>1280×720</option></select>
          <label htmlFor="video-fps">帧率</label><select id="video-fps" disabled><option>24 fps</option></select>
          <p>输出格式：MP4 · 432帧</p>
          <button disabled>确认配置并提交渲染</button>
          <p className="muted">本轮仅核对布局和固定配置，提交入口暂未接入此工作台，不会创建任务。</p>
          <Link to="/results">查看已有视频与任务</Link>
        </>}
      </section>
    </div>
    <footer className="workbench-actions"><button disabled={step === 0} onClick={() => navigate(step - 1)}>上一步</button>
      <span>{step + 1} / 3 · {steps[step]}</span>
      <button disabled={step === 2 || !confirmed} onClick={() => navigate(step + 1)}>下一步</button></footer>
  </section>
}
