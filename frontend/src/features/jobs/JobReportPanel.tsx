import { checkNames, phases, reviewLabels, type JobReport } from './report'
import type { RequestEvent } from '@/lib/api/client'
const checks: Record<string, string> = {
  passed: '通过',
  failed: '失败',
  not_recorded: '未记录',
  not_applicable: '不适用',
}
export function JobReportPanel({
  report,
  loading,
  error,
  trace,
  refresh,
}: {
  report?: JobReport
  loading: boolean
  error?: string
  trace?: RequestEvent
  refresh: () => void
}) {
  return (
    <section className="panel job-report">
      <div className="panel-heading">
        <h2>只读运行报告</h2>
        <button className="ui-button button-outline" disabled={loading} onClick={refresh}>
          重新读取报告
        </button>
      </div>
      {loading && (
        <p role="status" className="panel-note">
          正在读取报告…
        </p>
      )}
      {error && (
        <div role="alert" className="panel-note">
          {error}。报告刷新已停止，视频暂不可用；请手动重取。
          {trace?.trace_id && (
            <p>
              本次报告 trace_id：{trace.trace_id}；request_id：{trace.request_id ?? '未提供'}
            </p>
          )}
        </div>
      )}
      {report && (
        <div className="parameter-body">
          <dl className="data-list">
            <div>
              <dt>渲染阶段</dt>
              <dd>{report.runtime.phase ? phases[report.runtime.phase] : '未记录'}</dd>
            </div>
            <div>
              <dt>配置指纹</dt>
              <dd>
                <code>{report.configuration.configuration_sha256}</code>
              </dd>
            </div>
            <div>
              <dt>确认基线</dt>
              <dd>{report.configuration.baseline_id ?? '非V15任务或未记录'}</dd>
            </div>
            {report.configuration.controlled_parameters && (
              <div>
                <dt>实际受控参数</dt>
                <dd>
                  黑烟倍率{' '}
                  {report.configuration.controlled_parameters.parameters.smoke_density_scale}
                  ；曝光补偿 {
                    report.configuration.controlled_parameters.parameters.exposure_ev
                  }{' '}
                  EV；火舌高度{' '}
                  {report.configuration.controlled_parameters.parameters.flame_height_scale ?? 1}{' '}
                  倍；火焰发光{' '}
                  {report.configuration.controlled_parameters.parameters.fire_emission_scale ?? 1}{' '}
                  倍；主要蔓延{' '}
                  {report.configuration.controlled_parameters.parameters.spread_duration_s ?? 7}{' '}
                  秒；参数指纹 <code>{report.configuration.controlled_parameters.sha256}</code>
                </dd>
              </div>
            )}
            <div>
              <dt>技术校验（报告）</dt>
              <dd>{report.technical.status === 'passed' ? '通过' : '未完成或未通过'}</dd>
            </div>
            <div>
              <dt>人工视觉审核（报告）</dt>
              <dd>
                {reviewLabels[report.human_review.status]}
                {report.human_review.reviewed_at ? ` · ${report.human_review.reviewed_at}` : ''}
              </dd>
            </div>
            <div>
              <dt>视频核验</dt>
              <dd>
                {
                  {
                    verified: '当前字节核验通过',
                    invalid: '视频证据无效，禁止播放下载',
                    pending: '生成中',
                    not_ready: '尚不可用',
                    not_applicable: '不适用',
                  }[report.video.status]
                }
              </dd>
            </div>
            {report.video.sha256 && (
              <div>
                <dt>视频SHA256</dt>
                <dd>
                  <code>{report.video.sha256}</code>
                </dd>
              </div>
            )}
            <div>
              <dt>CPU累计 / 内存采样最大值</dt>
              <dd>
                {report.resources.cpu_seconds_max == null
                  ? '未记录'
                  : `${report.resources.cpu_seconds_max.toFixed(2)} 秒`}{' '}
                /{' '}
                {report.resources.rss_max_bytes == null
                  ? '未记录'
                  : `${(report.resources.rss_max_bytes / 1048576).toFixed(1)} MiB`}
              </dd>
            </div>
            <div>
              <dt>GPU显存采样最大值</dt>
              <dd>
                {report.resources.gpu_used_mb_max == null
                  ? '未记录'
                  : `${report.resources.gpu_used_mb_max.toFixed(1)} MiB（可见设备总量，非本任务独占）`}
              </dd>
            </div>
          </dl>
          <p className="tiny muted">
            技术完成不等于人工认可；审核来自绑定任务视频的文件记录，尚无账号身份认证。资源为采样统计，不代表瞬时峰值；未记录项不补造。
          </p>
          {report.failure && (
            <p role="alert">
              {report.failure.message}（{report.failure.code}）
            </p>
          )}
          <details>
            <summary>分项检查、追踪与阶段记录</summary>
            <dl className="data-list">
              {Object.entries(report.technical.checks).map(([k, v]) => (
                <div key={k}>
                  <dt>{checkNames[k]}</dt>
                  <dd>{checks[v]}</dd>
                </div>
              ))}
            </dl>
            <p>
              原提交 trace_id：{report.trace.submission.trace_id ?? '未记录'}；request_id：
              {report.trace.submission.request_id ?? '未记录'}
            </p>
            <p>
              本次报告 trace_id：
              {report.trace.report_request.trace_id ?? trace?.trace_id ?? '未记录'}；request_id：
              {report.trace.report_request.request_id ?? trace?.request_id ?? '未记录'}
            </p>
            <p className="tiny muted">
              最多40条协调器阶段事件，不是完整Blender原始日志。
              {report.operations.truncated ? '记录已截断。' : ''}
            </p>
            {report.operations.events.length ? (
              <ol>
                {report.operations.events.map((e, i) => (
                  <li key={i}>
                    {e.ts} · {phases[e.stage] ?? e.stage} · {e.event}
                    {e.duration_ms == null ? '' : ` · ${e.duration_ms.toFixed(1)}ms`}
                    {e.error_code ? ` · ${e.error_code}` : ''}
                  </li>
                ))}
              </ol>
            ) : (
              <p>暂无阶段事件记录。</p>
            )}
          </details>
        </div>
      )}
    </section>
  )
}
