import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { PageHeading } from '@/components/PageHeading'
import { StatusPanel } from '@/components/StatusPanel'
import { useResources } from '@/features/resources/context'
import { useJob } from '@/features/jobs/useJob'
import { useHistory } from '@/features/jobs/useHistory'
import { useReport } from '@/features/jobs/useReport'
import { JobReportPanel } from '@/features/jobs/JobReportPanel'
import { reviewLabels } from '@/features/jobs/report'
import { restoreSubmission } from '@/features/jobs/submission'
import { configurationEvidence } from '@/features/jobs/configurationEvidence'
import { recorder } from '@/lib/telemetry/operations'
import './results.css'

const active = ['created', 'preparing', 'rendering', 'encoding']
const states: Record<string, string> = { created: '等待处理', preparing: '正在准备', rendering: '渲染中', encoding: '正在生成视频', awaiting_visual_review: '生成完成 · 待人工审核', failed: '失败', interrupted: '已中断', unknown: '记录待核查' }
const failures: Record<string, string> = { render_failed: '渲染执行失败，请查看错误详情。', job_evidence_invalid: '任务记录校验未通过。', room_render_active: '已有渲染任务占用资源。', v15_engine_failed: '视频生成失败，请核对运行报告。' }
function dateLabel(id: string) {
  const match = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z_/.exec(id)
  if (!match) return '创建时间未提供'
  const value = new Date(`${match[1]}-${match[2]}-${match[3]}T${match[4]}:${match[5]}:${match[6]}Z`)
  return Number.isNaN(value.getTime()) ? '创建时间未提供' : value.toLocaleString('zh-CN', { hour12: false })
}

export function ResultsPage() {
  const r = useResources(), [query, setQuery] = useSearchParams()
  const pending = restoreSubmission()
  const scene = query.get('scene') ?? r.source?.scene_code ?? r.jobs[0]?.scene_code ?? pending?.payload.scene_code ?? null
  const history = useHistory(scene, r.jobs, r.status === 'connected')
  const requestedId = query.get('job') ?? undefined
  const fallback = [...history.items].sort((a, b) => b.job_id.localeCompare(a.job_id))[0]
  const selectedId = requestedId ?? fallback?.job_id ?? null
  const tracker = useJob(scene, r.status === 'connected' || requestedId ? selectedId : null)
  const job = tracker.job ?? history.items.find(j => j.job_id === selectedId && j.scene_code === scene)
  const report = useReport(job?.scene_code ?? scene, selectedId ?? undefined), evidence = report.report
  const state = evidence?.runtime.state ?? job?.runtime_state
  const frames = evidence?.runtime.completed_frames ?? job?.completed_frames, total = evidence?.runtime.total_frames ?? job?.total_frames
  const elapsed = evidence?.runtime.elapsed_seconds ?? job?.total_seconds
  const videoUrl = evidence?.video.status === 'verified' ? evidence.video.url : null
  const [failedVideo, setFailedVideo] = useState<string>(), [filter, setFilter] = useState('all')
  const [notice, setNotice] = useState<{ key: string; message: string }>()
  const key = `${scene}/${selectedId}`, mediaError = failedVideo === key
  const currentHistory = tracker.job ? [tracker.job, ...history.items.filter(j => j.job_id !== tracker.job!.job_id)] : history.items
  const list = [...currentHistory].sort((a, b) => b.job_id.localeCompare(a.job_id)).filter(j => filter === 'all' || (filter === 'active' ? active.includes(j.runtime_state) : filter === 'completed' ? j.runtime_state === 'awaiting_visual_review' : ['failed', 'interrupted', 'unknown'].includes(j.runtime_state)))
  const scenes = [...new Set([...r.sources.map(s => s.scene_code), ...r.jobs.map(j => j.scene_code).filter((s): s is string => !!s), ...(scene ? [scene] : [])])]
  const progress = frames != null && total != null && Number.isSafeInteger(frames) && Number.isSafeInteger(total) && total > 0 && frames >= 0 && frames <= total
  function refresh() { recorder.record('resource_refresh', () => { tracker.refresh(); report.refresh(); setFailedVideo(undefined) }) }
  function exportConfiguration() {
    if (!evidence || !selectedId) return
    try {
      recorder.record('artifact_export', () => {
        const url = URL.createObjectURL(new Blob([JSON.stringify(configurationEvidence(evidence), null, 2)], { type: 'application/json' }))
        const link = document.createElement('a'); link.href = url; link.download = `${selectedId}-configuration-summary.json`; link.click()
        setTimeout(() => URL.revokeObjectURL(url), 1000)
      })
      setNotice({ key, message: '已导出报告内配置摘要；不包含本地草稿，不是完整引擎快照。' })
    } catch { setNotice({ key, message: '导出失败，请重新读取报告。' }) }
  }
  return <section className="video-results">
    <PageHeading number="03" title="视频结果" description="选择任务，查看进度、播放并下载视频。" />
    <div className="video-results-layout">
      <aside className="panel video-task-list" aria-label="视频任务列表">
        <h2>任务列表</h2>
        <label htmlFor="result-scene">场景／房间</label>
        <select id="result-scene" value={scene ?? ''} disabled={!scenes.length} onChange={e => recorder.record('resource_select', () => { setQuery({ scene: e.target.value }); setFilter('all') })}>
          {!scenes.length && <option value="">暂无场景</option>}{scenes.map(s => <option key={s} value={s}>{s} / Room8</option>)}
        </select>
        <label htmlFor="result-status">任务状态</label>
        <select id="result-status" value={filter} onChange={e => recorder.record('resource_select', () => setFilter(e.target.value))}>
          <option value="all">全部</option><option value="active">处理中</option><option value="completed">生成完成</option><option value="failed">失败／中断／待核查</option>
        </select>
        <button className="ui-button button-outline" disabled={history.loading || r.status !== 'connected'} onClick={() => recorder.record('resource_refresh', history.refresh)}>刷新列表</button>
        {history.error && <p role="alert">列表读取失败，保留上次记录。{history.error}</p>}
        <p className="muted tiny">状态筛选作用于已加载任务；更早记录请加载更多。</p>
        {list.map(j => <button key={j.job_id} className="history-button" aria-pressed={selectedId === j.job_id} onClick={() => recorder.record('resource_select', () => setQuery({ scene: j.scene_code ?? scene ?? '', job: j.job_id }))}>
          <strong>{j.scene_code ?? '场景未提供'} / {j.room_id ?? '房间未提供'}</strong><span>{dateLabel(j.job_id)}</span><span>{states[j.runtime_state] ?? '未知状态'}</span>
          {active.includes(j.runtime_state) ? <small>视频生成中</small> : j.duration_seconds != null && <small>{j.duration_seconds}秒</small>}
        </button>)}
        {!list.length && <p role="status">{history.loading ? '正在读取任务…' : history.items.length ? '当前筛选下暂无任务。' : '暂无任务，请先在工作台完成配置。'}</p>}
        {history.hasMore && <button className="ui-button button-outline" disabled={history.loading} onClick={() => recorder.record('resource_refresh', history.more)}>加载更多</button>}
      </aside>
      <div className="video-results-main">
        <section className="panel video-result-card" aria-label="当前视频结果">
          <header><h2>{job ? `${job.scene_code ?? scene} / ${job.room_id ?? 'Room8'}` : selectedId ? '正在查询指定任务' : '请选择任务'}</h2><span>{state ? states[state] ?? '未知状态' : '尚未选择'}</span></header>
          {(tracker.error || report.error) && <p role="alert">连接或记录校验异常，状态待核对。{tracker.error ?? report.error}；不会重新提交渲染。</p>}
          {job && videoUrl && !mediaError ? <video key={key} className="results-video" aria-label="归档任务视频" src={videoUrl} controls preload="metadata" onError={() => setFailedVideo(key)} />
            : <StatusPanel state={mediaError || report.error ? 'error' : active.includes(state ?? '') || report.loading ? 'loading' : 'empty'} title={mediaError ? '视频读取失败' : active.includes(state ?? '') ? states[state!] : report.loading ? '正在核验视频报告…' : '当前任务无可用视频'}
              description={mediaError ? '请刷新状态并核对视频，不会重新渲染。' : ['failed', 'interrupted'].includes(state ?? '') ? '任务已停止，没有可交付视频。' : report.error ? '报告不可用时禁止播放和下载。' : '视频通过当前文件校验后开放播放与下载。'} />}
          {selectedId && <div className="video-result-summary">
            {progress && <label>已完成 {frames} / {total} 帧<progress value={frames} max={total} aria-label="真实渲染帧进度" /></label>}
            <p>已用时间：{elapsed == null ? '尚未提供' : `${Math.round(elapsed)}秒`}</p>
            {active.includes(state ?? '') && <p>正在自动查询进度；连接失败后停止刷新，不估算剩余时间。</p>}
            {['failed', 'interrupted'].includes(state ?? '') && <p role="status">{failures[evidence?.failure?.code ?? job?.error_code ?? ''] ?? '任务执行未完成，请展开错误详情查看原因。'}</p>}
            {evidence && <p>人工审核：{reviewLabels[evidence.human_review.status]}。技术完成不等于人工认可。</p>}
            <div className="result-actions">
              {job && videoUrl && !mediaError && <a className="ui-button button-outline" href={videoUrl} download={`${selectedId}.mp4`} onClick={() => recorder.record('artifact_export')}>下载已有视频</a>}
              <button className="ui-button button-outline" onClick={refresh}>刷新状态</button>
              <Link className="ui-button button-outline" to={scene === r.source?.scene_code ? '/workbench' : '/scenes'}>{scene === r.source?.scene_code ? '返回工作台' : '返回场景选择'}</Link>
            </div>
          </div>}
        </section>
        {evidence && <details className="panel video-result-details"><summary>查看本次配置</summary>
          <p>仅展示当前任务报告中的实际配置，不使用浏览器草稿。</p><p>方案：{job?.style_preset ?? '未提供'} · {job?.fps ?? '—'}帧／秒 · {job?.resolution?.join('×') ?? '分辨率未提供'}</p>
          {evidence.configuration.controlled_parameters && <dl>{Object.entries(evidence.configuration.controlled_parameters.parameters).map(([name, value]) => <div key={name}><dt>{({ smoke_density_scale: '烟雾密度倍率', exposure_ev: '曝光EV', flame_height_scale: '火舌高度倍率', fire_emission_scale: '火焰亮度倍率', spread_duration_s: '主要蔓延时长（秒）' } as Record<string, string>)[name] ?? name}</dt><dd>{value}</dd></div>)}</dl>}
          <button className="ui-button button-outline" onClick={exportConfiguration}>导出报告内配置摘要</button>{notice?.key === key && <p role="status">{notice.message}</p>}
        </details>}
        {selectedId && <details className="panel video-result-details"><summary>{['failed', 'interrupted'].includes(state ?? '') ? '错误详情与更多信息' : '更多信息'}</summary>
          <p>任务编号：<code>{selectedId}</code></p><p>错误编号：{evidence?.failure?.code ?? job?.error_code ?? '无错误码'}</p><p>资产版本：{job?.asset_version ?? '未提供'}</p>
          <p>提交追踪：{pending?.job_id === selectedId ? pending.submission_trace_id ?? pending.trace_id ?? '未提供' : '见报告'}</p>
          {pending?.job_id && pending.job_id !== selectedId && <Link to={`/results?scene=${encodeURIComponent(pending.payload.scene_code)}&job=${encodeURIComponent(pending.job_id)}`}>查看浏览器保存的原提交任务</Link>}
          {tracker.trace && <p>任务请求追踪：{tracker.trace.trace_id} / {tracker.trace.request_id ?? '未提供'}</p>}
          {evidence && <a className="ui-button button-outline" href={`/api/room-jobs/${selectedId}/report?scene_code=${encodeURIComponent(evidence.identity.scene_code)}&room_id=Room8`} download={`${selectedId}-report.json`}>下载任务运行报告</a>}
          <JobReportPanel report={evidence} loading={report.loading} error={report.error} trace={report.trace} refresh={report.refresh} />
        </details>}
      </div>
    </div>
  </section>
}
