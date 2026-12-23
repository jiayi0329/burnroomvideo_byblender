import { Link, useLocation } from 'react-router-dom'
import { useResources } from '@/features/resources/context'
import { recorder } from '@/lib/telemetry/operations'

const steps = [
  { path: '/scenes', label: '导入模型', hint: '输入厂商场景码' },
  { path: '/workbench', label: '处理与渲染', hint: '房间 → 火烟参数 → 视频设置' },
  { path: '/results', label: '成果下载', hint: '任务进度 → 视频与报告' },
]

export function WorkflowGuide() {
  const location = useLocation(), resources = useResources()
  const uploaded = new URLSearchParams(location.search).get('asset')
  const current = steps.find(s => s.path === location.pathname) ?? steps[0]
  if (['/scenes', '/workbench', '/processing', '/simulation', '/results'].includes(location.pathname)) return null
  return (
    <section className="workflow-guide" aria-label="业务流程与当前对象">
      <nav aria-label="业务步骤">
        {steps.map((s, i) => (
          <Link key={s.path} to={s.path === '/workbench' && uploaded ? `/workbench?asset=${encodeURIComponent(uploaded)}` : s.path}
            aria-current={current.path === s.path ? 'step' : undefined}
            onClick={() => recorder.record('navigate')}>
            <span className="workflow-number">{i + 1}</span>
            <span><strong>{s.label}</strong><small>{s.hint}</small></span>
          </Link>
        ))}
      </nav>
      <p className="workflow-context">
        <strong>当前对象</strong>
        {uploaded ? <span>上传资产 <code>{uploaded}</code> · 独立配置，不套用Room8参数</span>
          : resources.source ? <span>历史已登记房间：{resources.source.scene_code} / {resources.source.room_id} · {resources.source.asset_version}</span>
            : <span>尚未选择可用房间；请先连接服务或选择资产。</span>}
      </p>
    </section>
  )
}
