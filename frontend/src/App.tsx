import { useState } from 'react'
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import {
  Flame,
  Layers3,
  FolderKanban,
  Cable,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronRight,
} from 'lucide-react'
import { SceneLibraryPage } from '@/pages/SceneLibraryPage'
import { WorkbenchPage } from '@/pages/WorkbenchPage'
import { ResultsPage } from '@/pages/ResultsPage'
import { recorder } from '@/lib/telemetry/operations'
import { ResourceProvider } from '@/features/resources/ResourceProvider'
import { useResources } from '@/features/resources/context'
import { Button } from '@/components/ui/button'
import { WorkflowGuide } from '@/components/WorkflowGuide'

const navigation = [
  { to: '/scenes', title: '场景资源库', compact: '场景导入', subtitle: '数据与资产', icon: Layers3, number: '01' },
  {
    to: '/workbench',
    title: '火灾处理与渲染工作台',
    compact: '渲染工作台',
    subtitle: '房间 → 火烟 → 视频',
    icon: Flame,
    number: '02',
  },
  {
    to: '/results',
    title: '视频结果',
    compact: '视频结果',
    subtitle: '进度 · 播放 · 下载',
    icon: FolderKanban,
    number: '03',
  },
]
function LegacyWorkbenchRedirect({ step }: { step: string }) {
  const location = useLocation()
  const query = new URLSearchParams(location.search)
  query.set('step', step)
  return <Navigate to={`/workbench?${query}`} replace />
}
export function AppShell() {
  const [navigationOpen, setNavigationOpen] = useState(false)
  const resources = useResources()
  const location = useLocation()
  const current = navigation.find((n) => n.to === location.pathname) ?? navigation[0]
  return (
    <div className={`app-shell ${navigationOpen ? 'navigation-open' : 'navigation-closed'}`}>
      <aside className="sidebar">
        <button className="navigation-toggle" aria-label={navigationOpen ? '收起导航' : '展开导航'} aria-expanded={navigationOpen} aria-controls="primary-navigation"
          onClick={() => recorder.record('navigate', () => setNavigationOpen(value => !value))}>
          {navigationOpen ? <PanelLeftClose size={22} /> : <PanelLeftOpen size={22} />}
        </button>
        <NavLink to="/scenes" className="brand" aria-label="火灾可视化平台首页">
          <div className="brand-mark">
            <Flame size={25} />
          </div>
          <div>
            <strong>火灾可视化平台</strong>
            <small>空间 · 火灾 · 可视化</small>
          </div>
        </NavLink>
        <div className="sidebar-section">
          工作空间
        </div>
        <nav id="primary-navigation" aria-label="主导航">
          {navigation.map(({ to, title, compact, subtitle, icon: Icon, number }) => (
            <NavLink
              to={to}
              key={to}
              aria-label={title}
              title={title}
              onClick={() => recorder.record('navigate')}
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={19} />
              <span className="nav-compact-label" aria-hidden="true">{compact}</span>
              <div>
                <strong>{title}</strong>
                <small>{subtitle}</small>
              </div>
              <span>{number}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            工作空间 <ChevronRight size={13} />
            <span>{current.title}</span>
          </div>
          <div className="connection" title="显示最近一次元数据读取结果，不代表持续心跳">
            <span className="dot" />
            <Cable size={14} />
            {
              {
                unconfigured: '真实服务未配置',
                loading: '正在读取真实服务…',
                connected: resources.controlledEnabled
                  ? '真实服务已连接 · 自定义火烟入口已就绪'
                  : resources.v15Enabled
                    ? '真实服务已连接 · V15受控入口已就绪'
                    : resources.submitEnabled && resources.renderEnabled
                      ? '真实服务已连接 · 受控test入口已开启'
                      : '真实服务已连接 · 渲染提交关闭',
                error: '真实服务读取失败',
              }[resources.status]
            }
            <Button
              variant="ghost"
              disabled={resources.status === 'loading'}
              onClick={resources.refresh}
            >
              重新获取
            </Button>
            <span className="topbar-divider" />
            本地开发
            {resources.lastUpdated && (
              <time dateTime={resources.lastUpdated}>
                最近读取{' '}
                {new Date(resources.lastUpdated).toLocaleTimeString('zh-CN', { hour12: false })}
              </time>
            )}
          </div>
        </header>
        <main>
          <WorkflowGuide />
          {resources.status === 'error' && (
            <div className="connection-notice" role="alert">
              <strong>{resources.error ?? '服务读取失败'}</strong>
              <p>
                {resources.stale ? '正在显示上次成功读取的资源，非实时数据。' : '尚无可用资源。'}{' '}
                请确认前端/API连接；GLB与检查图另需保持MinIO隧道运行。连接恢复后点击顶部“重新获取”，不会自动创建或重试渲染任务。
              </p>
              {resources.traceId && <code>追踪编号：{resources.traceId}</code>}
            </div>
          )}
          {resources.status === 'loading' && resources.stale && (
            <p className="connection-notice" role="status">
              正在刷新；当前画面来自上次成功读取，尚未确认最新状态。
            </p>
          )}
          <Routes>
            <Route path="/" element={<Navigate to="/scenes" replace />} />
            <Route path="/scenes" element={<SceneLibraryPage />} />
            <Route path="/workbench" element={<WorkbenchPage />} />
            <Route path="/processing" element={<LegacyWorkbenchRedirect step="room" />} />
            <Route path="/simulation" element={<LegacyWorkbenchRedirect step="fire" />} />
            <Route path="/results" element={<ResultsPage />} />
            <Route path="*" element={<Navigate to="/scenes" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
export default function App() {
  return (
    <BrowserRouter>
      <ResourceProvider>
        <AppShell />
      </ResourceProvider>
    </BrowserRouter>
  )
}
