import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useJob } from '@/features/jobs/useJob'
import { useReport } from '@/features/jobs/useReport'
import { JobReportPanel } from '@/features/jobs/JobReportPanel'
import { reviewLabels } from '@/features/jobs/report'
import { preferredVideoJob } from '@/features/jobs/videoSelection'
import { restoreSubmission } from '@/features/jobs/submission'
import { Activity, Download, Fingerprint } from 'lucide-react'
import { PageHeading } from '@/components/PageHeading'
import { StatusPanel } from '@/components/StatusPanel'
import { useResources } from '@/features/resources/context'
import { Link } from 'react-router-dom'
import { recorder } from '@/lib/telemetry/operations'
import { configurationEvidence } from '@/features/jobs/configurationEvidence'
const states: Record<string, string> = {
  awaiting_visual_review: '技术完成 · 待人工审核',
  failed: '失败',
  interrupted: '中断',
  unknown: '证据不可核验',
  created: '已创建',
  preparing: '准备中',
  rendering: '渲染中',
  encoding: '编码中',
}
export function ResultsPage() {
  const r = useResources()
  const [query, setQuery] = useSearchParams()
  const pending = restoreSubmission()
  const scene = query.get('scene') ?? pending?.payload.scene_code ?? null
  const jobId = query.get('job') ?? pending?.job_id ?? null
  const tracker = useJob(scene, jobId)
  const v1 = preferredVideoJob(r.jobs, r.source?.asset_version)
  const job = jobId
    ? (tracker.job ?? r.jobs.find((j) => j.job_id === jobId && j.scene_code === scene))
    : (v1 ?? r.jobs[0])
  const report = useReport(job?.scene_code ?? scene, job?.job_id)
  const videoUrl = report.report?.video.status === 'verified' ? report.report.video.url : null
  const completedFrames = report.report?.runtime.completed_frames ?? job?.completed_frames
  const totalFrames = report.report?.runtime.total_frames ?? job?.total_frames
  const elapsed = report.report?.runtime.elapsed_seconds ?? job?.total_seconds
  const runtimeState = report.report?.runtime.state ?? job?.runtime_state
  const history =
    tracker.job && !r.jobs.some((j) => j.job_id === tracker.job?.job_id)
      ? [tracker.job, ...r.jobs]
      : r.jobs
  const [failedMediaJob, setFailedMediaJob] = useState<string>()
  const mediaError = Boolean(job && failedMediaJob === job.job_id)
  const [exportStatus, setExportStatus] = useState<{ jobId: string; message: string }>()
  function exportConfiguration() {
    if (!report.report || !job || report.report.identity.job_id !== job.job_id) return
    try {
      recorder.record('artifact_export', () => {
        const url = URL.createObjectURL(new Blob([JSON.stringify(configurationEvidence(report.report!), null, 2)], { type: 'application/json' }))
        const link = document.createElement('a')
        link.href = url; link.download = `${job.job_id}-configuration-summary.json`; link.click()
        setTimeout(() => URL.revokeObjectURL(url), 1000)
      })
      setExportStatus({ jobId: job.job_id, message: '已导出当前任务报告中的配置摘要；不是完整引擎快照，不包含本地演示草稿。' })
    } catch { setExportStatus({ jobId: job.job_id, message: '配置摘要导出失败，请保留当前任务编号并重新读取报告。' }) }
  }
  return (
    <>
      <PageHeading
        number="04"
        title="任务与成果中心"
        description="恢复指定任务、查看真实进度并交付对应视频；不自动重试渲染。"
      />
      {jobId && (
        <div className="connection-notice">
          <p>
            当前任务：{jobId} {tracker.loading ? '正在读取…' : ''}
          </p>
          {tracker.error && <p role="alert">{tracker.error}。进度已停止刷新，请手动重取。</p>}
          <button className="ui-button button-outline" onClick={tracker.refresh}>
            重新读取任务
          </button>
          {tracker.trace && (
            <p>
              trace_id：{tracker.trace.trace_id}{' '}
              {tracker.trace.request_id ? `request_id：${tracker.trace.request_id}` : ''}
            </p>
          )}
          {pending?.job_id === jobId && (
            <p>
              提交追踪：{pending.submission_trace_id ?? pending.trace_id ?? '未提供'}；
              {pending.request_id ?? '无提交request_id'}
            </p>
          )}
        </div>
      )}
      <div className="results-layout">
        <section className="panel history-panel">
          <div className="panel-heading">
            <h2>
              <Activity size={17} />
              真实任务历史
            </h2>
          </div>
          {history.length ? (
            history.map((j) => (
              <button
                key={j.job_id}
                className="history-button"
                aria-pressed={job?.job_id === j.job_id}
                onClick={() => {
                  setQuery({
                    scene: j.scene_code ?? r.source?.scene_code ?? scene ?? '',
                    job: j.job_id,
                  })
                  setFailedMediaJob(undefined)
                  setExportStatus(undefined)
                }}
              >
                <code>{j.job_id}</code>
                <span className="job-state">{states[j.runtime_state] ?? j.runtime_state}</span>
              </button>
            ))
          ) : (
            <StatusPanel
              state={r.status === 'loading' ? 'loading' : r.status === 'error' ? 'error' : 'empty'}
              title="暂无可显示的任务"
              description={r.error ?? '连接来源后读取已有历史，不生成演示记录。'}
              traceId={r.traceId}
            />
          )}
        </section>
        <div className="results-main">
          <section className="panel">
            <div className="panel-heading">
              <h2>已有视频成果</h2>
              <span className="badge">
                {job?.style_preset === 'v15_controlled'
                  ? 'V15 · 受控参数实验'
                  : job?.style_preset === 'v15'
                    ? 'V15 · 18秒分镜'
                    : job?.preset === 'final'
                      ? '正式档归档'
                      : '历史任务'}
              </span>
            </div>
            {job && videoUrl && !mediaError ? (
              <video
                className="results-video"
                key={job.job_id}
                aria-label="归档任务视频"
                src={videoUrl}
                controls
                preload="metadata"
                onError={() => setFailedMediaJob(job.job_id)}
              />
            ) : (
              <StatusPanel
                state={mediaError ? 'error' : 'empty'}
                title={mediaError ? '视频读取失败' : '当前任务无可用视频'}
                description={
                  report.loading
                    ? '正在核验视频报告…'
                    : mediaError ? '视频资源读取失败。请重新获取视频并复核报告，不会重新渲染。'
                      : report.error ? '报告读取或归属核验失败，已停止播放与下载；请重新读取报告。'
                        : ['failed', 'interrupted'].includes(runtimeState ?? '') ? '当前任务失败或中断，没有可交付视频。请查看错误摘要与报告，不会借用其他任务成果。'
                          : ['created', 'preparing', 'rendering', 'encoding'].includes(runtimeState ?? '') ? '任务尚在执行；实际视频通过技术校验后才开放播放和下载。'
                            : '仅播放报告中当前字节核验通过的实际文件；报告不可用时禁止播放及下载。'
                }
              />
            )}
            <div className="result-actions">
              {job && videoUrl && !mediaError ? (
                <a
                  className="ui-button button-outline"
                  href={videoUrl}
                  download={job.job_id + '.mp4'}
                >
                  <Download size={14} />
                  下载已有视频
                </a>
              ) : null}
              {mediaError && (
                <button
                  className="ui-button button-outline"
                  onClick={() => recorder.record('media_retry', () => { setFailedMediaJob(undefined); report.refresh() })}
                >
                  重新获取视频
                </button>
              )}
            </div>
          </section>
          <section className="panel deliverables" aria-label="当前任务下载与来源">
            <div className="panel-heading"><h2>下载与来源</h2></div>
            <div className="parameter-body">
              <p>仅交付当前选中任务的成果。历史房间模型、上传原文件与CPU派生模型分别管理，不混入本任务。</p>
              <dl className="data-list">
                <div><dt>当前任务</dt><dd><code>{job?.job_id ?? '未选择'}</code></dd></div>
                <div><dt>视频文件</dt><dd>{videoUrl && !mediaError ? `MP4 · ${((report.report?.video.bytes ?? 0) / 1024 / 1024).toFixed(2)} MiB；通过上方“下载已有视频”保存` : '尚不可下载，请查看视频与报告状态'}</dd></div>
                <div><dt>配置来源</dt><dd>{report.report ? report.report.configuration.controlled_parameters ? '后端报告中的实际受控参数' : '后端报告中的冻结方案与配置指纹；未提供自由参数' : '尚无已核验报告，不导出本地草稿代替实际配置'}</dd></div>
              </dl>
              {report.report && job && <div className="download-actions">
                <a className="ui-button button-outline" href={`/api/room-jobs/${job.job_id}/report?scene_code=${encodeURIComponent(report.report.identity.scene_code)}&room_id=Room8`} download={`${job.job_id}-report.json`}>下载任务运行报告</a>
                <button className="ui-button button-outline" onClick={exportConfiguration}>导出报告内配置摘要</button>
              </div>}
              {exportStatus?.jobId === job?.job_id && <p role="status">{exportStatus?.message}</p>}
              <p className="tiny muted">配置摘要仅摘录已读取报告，不是完整BLEND工程或引擎配置快照；本任务未提供的文件不会伪造下载入口。</p>
              <div className="download-actions"><Link to="/scenes#registered-downloads">历史房间GLB与检查图 →</Link><Link to="/scenes#model-import">上传原文件与新资产派生成果 →</Link></div>
            </div>
          </section>
          <section className="panel">
            <div className="panel-heading">
              <h2>任务进度与结果</h2>
            </div>
            {job ? (
              <>
                <dl className="data-list">
                  <div>
                    <dt>任务编号</dt>
                    <dd>
                      <code>{job.job_id}</code>
                    </dd>
                  </div>
                  <div>
                    <dt>实际状态</dt>
                    <dd>{runtimeState ? (states[runtimeState] ?? runtimeState) : '未提供'}</dd>
                  </div>
                  <div>
                    <dt>帧数</dt>
                    <dd>
                      {completedFrames ?? '—'} / {totalFrames ?? '—'}
                    </dd>
                  </div>
                  <div>
                    <dt>本次尝试耗时</dt>
                    <dd>{elapsed == null ? '未提供' : elapsed.toFixed(3) + ' 秒'}</dd>
                  </div>
                  <div>
                    <dt>人工审核</dt>
                    <dd>
                      {report.report
                        ? reviewLabels[report.report.human_review.status]
                        : '等待报告核验'}
                    </dd>
                  </div>
                  <div>
                    <dt>错误摘要</dt>
                    <dd>{report.report?.failure?.code ?? job.error_code ?? '无错误码'}</dd>
                  </div>
                  <div>
                    <dt>技术校验</dt>
                    <dd>
                      {report.report
                        ? report.report.technical.status === 'passed'
                          ? '已通过'
                          : '未完成或未通过'
                        : '等待报告核验'}
                    </dd>
                  </div>
                  <div>
                    <dt>房间 / 资产版本</dt>
                    <dd>
                      {job.room_id ?? r.source?.room_id ?? '未提供'} /{' '}
                      {job.asset_version ?? '未提供'}
                    </dd>
                  </div>
                  <div>
                    <dt>配置摘要</dt>
                    <dd>
                      {job.style_preset ?? '—'} / {job.preset ?? '—'} / {job.camera_mode ?? '—'} /{' '}
                      {job.fps ?? '—'}帧每秒 / {job.resolution?.join('×') ?? '—'}
                    </dd>
                  </div>
                </dl>
                {completedFrames != null && totalFrames != null && totalFrames > 0 ? (
                  <div className="runtime-progress">
                    <label>
                      服务器记录的完成帧数
                      <progress value={completedFrames} max={totalFrames} />
                    </label>
                  </div>
                ) : null}
              </>
            ) : (
              <p className="panel-note">尚未选择任务。</p>
            )}
          </section>
          {job && (
            <JobReportPanel
              report={report.report}
              loading={report.loading}
              error={report.error}
              trace={report.trace}
              refresh={report.refresh}
            />
          )}
          <details className="panel diagnostics">
            <summary className="panel-heading">
              <h2>
                <Fingerprint size={17} />
                API 诊断与追踪
              </h2>
            </summary>
            <dl className="data-list">
              <div>
                <dt>读取状态</dt>
                <dd>{r.status}</dd>
              </div>
              <div>
                <dt>最近失败追踪编号</dt>
                <dd>{r.traceId ?? '无失败编号'}</dd>
              </div>
              <div>
                <dt>读取方式</dt>
                <dd>任务查询与视频为本机同源只读请求；受控提交由独立开关保护</dd>
              </div>
            </dl>
            <p className="panel-note">
              代理读请求记录脱敏JSONL，复用既有日志字段；前端按钮全链路接收、授权日志查询仍待接入。不会向浏览器公开签名URL或服务器原始日志。
            </p>
          </details>
        </div>
      </div>
    </>
  )
}
