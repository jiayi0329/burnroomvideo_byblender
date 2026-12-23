import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AppShell } from './App'
import { StatusPanel } from '@/components/StatusPanel'
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
function open(path = '/scenes') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell />
    </MemoryRouter>,
  )
}
describe('中文前端业务骨架', () => {
  it('统一错误显示安全摘要与追踪信息，支持所有资源状态', () => {
    const { rerender } = render(
      <StatusPanel
        state="error"
        title="视频加载失败"
        description="请凭追踪编号排查"
        traceId="trace-safe"
        jobId="job-safe"
      />,
    )
    expect(screen.getByRole('alert').textContent).toContain('trace-safe')
    expect(screen.getByRole('alert').textContent).toContain('job-safe')
    for (const state of ['unconnected', 'loading', 'empty', 'success'] as const) {
      rerender(<StatusPanel state={state} title="资源状态" />)
      expect(screen.getByRole('status')).toBeTruthy()
    }
  })
  it('未知路由回到资源库', () => {
    open('/missing')
    expect(screen.getByRole('heading', { level: 1, name: '导入云端模型' })).toBeTruthy()
  })
})
