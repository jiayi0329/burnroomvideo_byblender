import { afterEach, it, expect, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Context, empty } from './context'
import { SpatialPanel } from './SpatialPanel'
import { recorder } from '@/lib/telemetry/operations'
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})
// Synthetic contract inputs, not Room8 evidence.
const source = {
  scene_code: 'fixture-scene',
  room_id: 'Room8',
  database_room_id: 1,
  layout_version_id: 1,
  asset_version: 'fixture-version',
}
const hash = 'a'.repeat(64)
const props = {
  ...empty,
  source,
  spatialEnabled: true,
  assets: [{ id: 1, kind: 'room_glb', sha256: hash, size_bytes: 1, uploaded: true }],
  points: [
    { device: 22, x: 1, y: 1, z: 0, review_kind: 'interior' },
    { device: 32, x: 0, y: 0, z: 0, review_kind: 'boundary' },
  ],
  jobs: [
    {
      job_id: 'fixture-job',
      runtime_state: 'awaiting_visual_review',
      technical_complete: true,
      preset: 'final',
      asset_version: source.asset_version,
    },
  ],
}
const data = {
  scene_code: source.scene_code,
  room_id: 'Room8',
  asset_version: source.asset_version,
  file_job_id: 'fixture-job',
  verified: true,
  verification_scope: 'file_consistency_only',
  source: { glb_sha256: hash },
  boundary: {
    polygon_raw_xy: [
      [0, 0],
      [2, 0],
      [2, 2],
      [0, 2],
    ],
    floor_z: -1.35,
  },
  members: { interior: [22], boundary: [32] },
  ignition: { device: 22, position_raw_xyz: [1, 1, 0] },
}
it('未批准时不访问新接口；摘要与GLB和点位一致才绘制，换版本立即移除旧图', async () => {
  const fetcher = vi.fn(async () => new Response(JSON.stringify(data)))
  vi.stubGlobal('fetch', fetcher)
  const { rerender } = render(
    <Context.Provider value={{ ...props, spatialEnabled: false }}>
      <SpatialPanel />
    </Context.Provider>,
  )
  expect(fetcher).not.toHaveBeenCalled()
  rerender(
    <Context.Provider value={props}>
      <SpatialPanel />
    </Context.Provider>,
  )
  await screen.findByRole('img', { name: '已核验Room8边界与真实点位' })
  expect(screen.getByText(/历史起火点22/)).toBeDefined()
  rerender(
    <Context.Provider value={{ ...props, source: { ...source, asset_version: 'other' } }}>
      <SpatialPanel />
    </Context.Provider>,
  )
  expect(screen.queryByRole('img')).toBeNull()
})
it('拒绝错误GLB指纹，不展示猜测边界', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () => new Response(JSON.stringify({ ...data, source: { glb_sha256: 'b'.repeat(64) } })),
    ),
  )
  render(
    <Context.Provider value={props}>
      <SpatialPanel />
    </Context.Provider>,
  )
  await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('拒绝绘制'))
  expect(screen.queryByRole('img')).toBeNull()
})

it('初始空白只读，点击检测才读取并填值，保留工程假设和操作日志', async () => {
  const known = { ...source, scene_code: 'KK-EEz16cmU14', asset_version: '20261102T025550Z-7f677509' }
  const fetcher = vi.fn(async () => new Response(JSON.stringify({ ...data, scene_code: known.scene_code, asset_version: known.asset_version })))
  vi.stubGlobal('fetch', fetcher)
  const log = vi.spyOn(recorder, 'record')
  render(<Context.Provider value={{ ...props, status: 'connected', source: known, jobs: [{ ...props.jobs[0], asset_version: known.asset_version }] }}><SpatialPanel summary /></Context.Provider>)
  expect(fetcher).not.toHaveBeenCalled()
  for (const input of screen.getAllByRole('textbox') as HTMLInputElement[]) {
    expect(input.value).toBe(''); expect(input.readOnly).toBe(true)
  }
  fireEvent.click(screen.getByRole('button', { name: '一键检测' }))
  await screen.findByDisplayValue('4个顶点（已有配置）')
  expect(screen.getByDisplayValue('-1.35米（工程参考）')).toBeTruthy()
  expect(screen.getByDisplayValue('1.85米（视频预设，非实测）')).toBeTruthy()
  expect(screen.getByDisplayValue('3.20米（工程值，非实测）')).toBeTruthy()
  expect(screen.getByDisplayValue('暂不支持')).toBeTruthy()
  expect(screen.getByDisplayValue('本次未检测')).toBeTruthy()
  expect(screen.queryByText('查看边界、点位与数据来源')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: '一键检测' }))
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
  expect(log).toHaveBeenCalledWith('resource_refresh', expect.any(Function))
})

it('其他资产不套用Room8工程屋顶，读取失败不显示地面或边界值', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })))
  render(<Context.Provider value={{ ...props, status: 'connected' }}><SpatialPanel summary /></Context.Provider>)
  fireEvent.click(screen.getByRole('button', { name: '一键检测' }))
  await screen.findByRole('alert')
  for (const input of screen.getAllByRole('textbox') as HTMLInputElement[]) expect(input.value).toBe('')
  expect(screen.queryByText(/-1.35米/)).toBeNull()
  expect(screen.queryByText(/已有边界/)).toBeNull()
})
