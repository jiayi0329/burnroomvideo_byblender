import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Context, empty } from '@/features/resources/context'
import { WorkbenchParameters } from './WorkbenchParameters'
import { controlledDefaults } from '@/features/jobs/controlled'
import { controlledPayload, restoreSubmission, submissionSlot } from '@/features/jobs/submission'
import { recorder } from '@/lib/telemetry/operations'

const source = { scene_code: 'TEST', room_id: 'Room8', asset_version: 'version-a', layout_version_id: 1, database_room_id: 1 }
beforeEach(() => {
  const values = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => values.set(key, value), removeItem: (key: string) => values.delete(key), clear: () => values.clear() })
})
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })
function ui(step: number, enabled = true, sourceConfirmed = true) {
  return <MemoryRouter><Context.Provider value={{ ...empty, status: 'connected', source, controlledAvailable: true, controlledEnabled: enabled, v15Enabled: enabled }}>
    <WorkbenchParameters step={step} sourceConfirmed={sourceConfirmed} />
  </Context.Provider></MemoryRouter>
}
function useCustom() { fireEvent.change(screen.getByLabelText('渲染方案'), { target: { value: 'v15_controlled' } }) }
function change(name: string, value: string) { fireEvent.change(screen.getByRole('spinbutton', { name }), { target: { value } }) }
async function proceed(view: ReturnType<typeof render>, enabled = true) {
  fireEvent.click(screen.getByRole('button', { name: '确认参数并继续' }))
  await waitFor(() => expect((screen.getByRole('button', { name: '确认参数并继续' }) as HTMLButtonElement).disabled).toBe(false))
  view.rerender(ui(2, enabled))
}
async function generate() {
  fireEvent.click(screen.getByRole('button', { name: '生成视频' }))
  await screen.findByRole('dialog', { name: '确认生成视频' })
  fireEvent.click(screen.getByRole('button', { name: '确认生成' }))
}

it('确认并继续自动核对五项参数，最终仅一次生成确认，提交值不改变', async () => {
  const fetcher = vi.fn<typeof fetch>(async (path, init) => {
    const body = JSON.parse(String(init?.body))
    return new Response(JSON.stringify(path === '/api/room-jobs/controlled-preflight'
      ? { scope: 'configuration_only_not_asset_or_gpu_preflight', creates_task: false, parameter_snapshot: { parameters: body.parameters } }
      : { job_id: 'controlled-fixture', scene_code: source.scene_code, room_id: 'Room8' }))
  })
  vi.stubGlobal('fetch', fetcher)
  const log = vi.spyOn(recorder, 'record'), view = render(ui(1)); useCustom()
  change('火焰亮度数值', '0.55')
  expect((screen.getByRole('button', { name: '确认参数并继续' }) as HTMLButtonElement).disabled).toBe(true)
  change('火焰亮度数值', '0.8'); change('黑烟密度数值', '1.25'); change('主要蔓延时长数值', '9'); change('画面曝光数值', '-0.2')
  fireEvent.change(screen.getByRole('slider', { name: '火舌高度（倍）' }), { target: { value: '1.2' } })
  expect((screen.getByRole('spinbutton', { name: '火舌高度数值' }) as HTMLInputElement).value).toBe('1.2')
  await proceed(view)
  expect(screen.queryByRole('button', { name: '核对实际配置（不渲染）' })).toBeNull()
  expect(screen.queryByRole('checkbox', { name: /我已核对/ })).toBeNull()
  expect(localStorage.getItem(submissionSlot)).toBeNull()
  await generate()
  await waitFor(() => expect(restoreSubmission()?.job_id).toBe('controlled-fixture'))
  const expected = { smoke_density_scale: 1.25, exposure_ev: -0.2, flame_height_scale: 1.2, fire_emission_scale: 0.8, spread_duration_s: 9 }
  expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body))).toEqual({ ...controlledPayload(source, expected), confirm_render: false })
  expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body))).toEqual(controlledPayload(source, expected))
  expect(controlledDefaults.flame_height_scale).toBe(1)
  expect(log).toHaveBeenCalledWith('draft_change', expect.any(Function))
})

it('参数修改撤销确认，关闭渲染窗口可校验但不能生成', async () => {
  const fetcher = vi.fn<typeof fetch>(async (_path, init) => new Response(JSON.stringify({ scope: 'configuration_only_not_asset_or_gpu_preflight', creates_task: false, parameter_snapshot: { parameters: JSON.parse(String(init?.body)).parameters } })))
  vi.stubGlobal('fetch', fetcher)
  const view = render(ui(1, false)); useCustom(); await proceed(view, false)
  expect((screen.getByRole('button', { name: '生成视频' }) as HTMLButtonElement).disabled).toBe(true)
  view.rerender(ui(1, false)); change('火舌高度数值', '1.1'); view.rerender(ui(2, false))
  expect((screen.getByRole('button', { name: '生成视频' }) as HTMLButtonElement).disabled).toBe(true)
  expect(fetcher).toHaveBeenCalledTimes(1)
})

it('固定方案不带自定义参数；空值阻止继续，默认恢复记录操作', async () => {
  const fetcher = vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ job_id: 'fixed-fixture', scene_code: 'TEST', room_id: 'Room8' })))
  vi.stubGlobal('fetch', fetcher)
  const log = vi.spyOn(recorder, 'record'), view = render(ui(1)); useCustom(); change('火舌高度数值', '')
  expect((screen.getByRole('button', { name: '确认参数并继续' }) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByRole('button', { name: '恢复默认参数' }))
  expect(log).toHaveBeenCalledWith('draft_reset', expect.any(Function))
  change('火舌高度数值', '1.25'); fireEvent.change(screen.getByLabelText('渲染方案'), { target: { value: 'v15' } })
  await proceed(view); await generate()
  await waitFor(() => expect(fetcher).toHaveBeenCalledOnce())
  expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body)).parameters).toBeUndefined()
})

it('无任务ID的原请求仍然锁定，不清除也不新建', async () => {
  const saved = JSON.stringify({ key: 'original-pending-key', payload: controlledPayload(source, { ...controlledDefaults, flame_height_scale: 1.25 }) })
  localStorage.setItem(submissionSlot, saved)
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  const view = render(ui(1)); await proceed(view)
  fireEvent.click(screen.getByRole('button', { name: '生成视频' }))
  await screen.findByText(/上次提交结果尚未确认/)
  expect(screen.queryByRole('dialog')).toBeNull(); expect(fetcher).not.toHaveBeenCalled()
  expect(localStorage.getItem(submissionSlot)).toBe(saved)
})

it('后端参数校验失败不继续，也不创建任务', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })))
  const next = vi.fn()
  render(<MemoryRouter><Context.Provider value={{ ...empty, source, status: 'connected', controlledAvailable: true }}><WorkbenchParameters step={1} sourceConfirmed onContinue={next} /></Context.Provider></MemoryRouter>)
  useCustom(); fireEvent.click(screen.getByRole('button', { name: '确认参数并继续' }))
  await screen.findByRole('alert'); expect(next).not.toHaveBeenCalled(); expect(localStorage.getItem(submissionSlot)).toBeNull()
})
