import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react'
import { SpatialReview } from './SpatialReview'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
const assetId = 'asset-' + 'a'.repeat(32),
  version = 'spatial-' + 'b'.repeat(32)
it('不合法工程高度不能保存，合法高度摘要不冒充表面核验', () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  render(<SpatialReview assetId={assetId} version={version} enabled />)
  fireEvent.change(screen.getByLabelText('参考地面Z'), { target: { value: '1' } })
  fireEvent.change(screen.getByLabelText('假设屋顶Z'), { target: { value: '0' } })
  fireEvent.click(screen.getByRole('checkbox'))
  expect(screen.getByText(/假设净高须为0.2—20米/, { selector: '.configuration-summary p' })).toBeTruthy()
  expect((screen.getByRole('button', { name: '核验并保存空间上下文（CPU）' }) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('参考地面Z'), { target: { value: '-1.3' } })
  fireEvent.change(screen.getByLabelText('假设屋顶Z'), { target: { value: '1.85' } })
  expect(screen.getByText(/假设净高：3.150 米/)).toBeTruthy()
  expect(screen.getByText('尚未选择本资产起火参考点。')).toBeTruthy()
  expect(fetcher).not.toHaveBeenCalled()
})
const savedReview = {
  review_id: 'review-' + 'c'.repeat(32),
  height_m: 2,
  configuration: { floor_z_m: 0, roof_z_m: 2 },
  counts: { interior: 1, boundary: 0, outside: 0 },
  points: [
    {
      id: 'camera-X',
      position: [0.2, 0.2, 5],
      xy_membership: 'interior',
      within_configured_height: false,
    },
  ],
  ignition: {
    point_id: 'camera-X',
    surface_position: [0.2, 0.2, 0],
    root_position: [0.2, 0.2, 0.03],
  },
}
function storage() {
  const values = new Map<string, string>()
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => values.get(k) ?? null,
      setItem: (k: string, v: string) => values.set(k, v),
      removeItem: (k: string) => values.delete(k),
    },
  })
  return values
}
async function enter() {
  fireEvent.click(screen.getByRole('button', { name: '读取点位与已保存核验' }))
  await screen.findByRole('option', { name: /camera-X/ })
  fireEvent.change(screen.getByLabelText('参考地面Z'), { target: { value: '0' } })
  fireEvent.change(screen.getByLabelText('假设屋顶Z'), { target: { value: '2' } })
  fireEvent.change(screen.getByLabelText('起火参考扫描点'), { target: { value: 'camera-X' } })
  fireEvent.click(screen.getByRole('checkbox'))
}
it('实际读取资产点位后确认保存，显示底座与工程假设，修改撤销确认', async () => {
  const values = storage()
  const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      expect(JSON.parse(init.body as string)).toMatchObject({
        floor_z_m: 0,
        roof_z_m: 2,
        ignition_point_id: 'camera-X',
        height_basis: 'engineering_assumption',
      })
      return new Response(JSON.stringify(savedReview))
    }
    return new Response(
      JSON.stringify(
        String(path).endsWith('/spatial-points')
          ? { points: [{ id: 'camera-X', position: [0.2, 0.2, 5] }] }
          : { reviews: [] },
      ),
    )
  })
  vi.stubGlobal('fetch', fetcher)
  render(<SpatialReview assetId={assetId} version={version} enabled />)
  const button = screen.getByRole('button', {
    name: '核验并保存空间上下文（CPU）',
  }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  await enter()
  fireEvent.click(button)
  await screen.findByRole('link', { name: '下载空间核验报告' })
  expect(screen.getByText(/候选底座 XYZ 0.2, 0.2, 0.03/)).toBeTruthy()
  expect(values.size).toBe(0)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.change(screen.getByLabelText('假设屋顶Z'), { target: { value: '3' } })
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
})
it('网络结果未知保留原键，阻止换配置提交，可恢复原草稿', async () => {
  const values = storage()
  let posts = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') {
        posts++
        throw Error('offline')
      }
      return new Response(
        JSON.stringify(
          String(path).endsWith('/spatial-points')
            ? { points: [{ id: 'camera-X', position: [0.2, 0.2, 5] }] }
            : { reviews: [] },
        ),
      )
    }),
  )
  render(<SpatialReview assetId={assetId} version={version} enabled />)
  await enter()
  const button = screen.getByRole('button', { name: '核验并保存空间上下文（CPU）' })
  fireEvent.click(button)
  await screen.findByText(/连接或本地记录读取失败/)
  expect(values.size).toBe(1)
  fireEvent.change(screen.getByLabelText('假设屋顶Z'), { target: { value: '3' } })
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(button)
  await screen.findByText(/存在结果未确认的原配置/)
  expect(posts).toBe(1)
  fireEvent.click(screen.getByRole('button', { name: '恢复原待核对配置' }))
  expect((screen.getByLabelText('假设屋顶Z') as HTMLInputElement).value).toBe('2')
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
  await waitFor(() => expect(values.size).toBe(1))
})
