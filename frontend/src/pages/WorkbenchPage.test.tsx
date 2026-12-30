import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AppShell } from '@/App'
import { recorder } from '@/lib/telemetry/operations'

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })
function open(path: string) { return render(<MemoryRouter initialEntries={[path]}><AppShell /></MemoryRouter>) }

it('三个主入口完整，模型预览不伪造视频或空间检测', () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  open('/scenes')
  for (const title of ['火灾处理与渲染工作台', '视频结果', '场景资源库']) {
    fireEvent.click(screen.getByRole('link', { name: new RegExp(title) }))
    expect(screen.getByRole('heading', { level: 1, name: title === '场景资源库' ? '导入云端模型' : title })).toBeTruthy()
  }
  fireEvent.click(screen.getByRole('link', { name: /火灾处理与渲染工作台/ }))
  expect(screen.queryByText('点击一键检测后显示结果；以下项目只读。')).toBeNull()
  expect(screen.getByLabelText('参考地面高度')).toBeTruthy()
  expect((screen.getByRole('button', { name: '一键检测' }) as HTMLButtonElement).disabled).toBe(true)
  expect(document.querySelector('video,canvas,progress')).toBeNull()
  expect(fetcher).not.toHaveBeenCalled()
})

it('合并入口且旧处理链接保留独立资产，不借用Room8', () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  open('/processing?asset=asset-new')
  expect(screen.getByRole('heading', { name: '火灾处理与渲染工作台' })).toBeTruthy()
  expect(screen.getByText('独立资产：请先完成该资产的空间配置')).toBeTruthy()
  expect((screen.getByRole('button', { name: '下一步' }) as HTMLButtonElement).disabled).toBe(true)
  expect(fetcher).not.toHaveBeenCalled()
})

it('三项视频模式均展示禁用，切镜5秒时长18秒，不发送请求', () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  open('/workbench?step=video')
  for (const name of ['多机位分镜（当前V15）', '固定镜头', '跟踪镜头']) {
    expect((screen.getByRole('radio', { name }) as HTMLInputElement).closest('fieldset')?.disabled).toBe(true)
  }
  const cut = screen.getByLabelText('切镜时间（秒）') as HTMLInputElement
  const duration = screen.getByLabelText('自由时长（秒）') as HTMLInputElement
  expect([cut.value, duration.value]).toEqual(['5', '18'])
  expect(cut.disabled && duration.disabled).toBe(true)
  expect((screen.getByRole('button', { name: '生成视频' }) as HTMLButtonElement).disabled).toBe(true)
  expect(fetcher).not.toHaveBeenCalled()
})

it('工作台步骤回退复用操作记录器，不触发任务', () => {
  const record = vi.spyOn(recorder, 'record')
  open('/workbench?step=video')
  fireEvent.click(screen.getByRole('button', { name: '上一步' }))
  expect(screen.getByRole('heading', { name: '火灾渲染参数' })).toBeTruthy()
  expect(record).toHaveBeenCalledWith('navigate', expect.any(Function))
})
