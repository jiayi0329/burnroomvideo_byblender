import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { RoomPreview } from './RoomPreview'
import { RoomPlan } from './RoomPlan'
import { recorder } from '@/lib/telemetry/operations'
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
it('平面切换复用已核验边界，仅展示参考位置，不虚构传播路线或提交任务', () => {
  const fetcher = vi.fn(), record = vi.spyOn(recorder, 'record')
  vi.stubGlobal('fetch', fetcher)
  const data = { file_job_id: 'example', boundary: { polygon_raw_xy: [[0,0],[2,0],[2,2],[0,2]], floor_z: 0 },
    ignition: { device: 5, position_raw_xyz: [1,1,1.6] }, members: { interior: [5], boundary: [] }, source: { glb_sha256: 'a'.repeat(64) } }
  const { rerender } = render(<RoomPreview modelOnly plan={<RoomPlan data={data} />} />)
  fireEvent.click(screen.getByRole('button', { name: '平面示意' }))
  expect(screen.getByRole('img', { name: '房间边界与起火参考区域' })).toBeTruthy()
  expect(screen.getByText('传播路径尚未配置')).toBeTruthy()
  expect(document.querySelector('polyline')).toBeNull()
  expect(document.querySelector('circle')?.getAttribute('fill')).toBe('#ff624d')
  expect(record).toHaveBeenCalledWith('preview_tab', expect.any(Function))
  rerender(<RoomPreview modelOnly plan={<RoomPlan />} />)
  expect(screen.queryByRole('img', { name: '房间边界与起火参考区域' })).toBeNull()
  expect(screen.getByText('请先完成空间检测或保存房间边界。')).toBeTruthy()
  expect(fetcher).not.toHaveBeenCalled()
  record.mockRestore()
})
it('媒体读取失败显示安全追踪号，手动重取成功，切换资源不保留旧错误', async () => {
  let failed = true
  const fetcher = vi.fn(
    async () =>
      new Response(null, {
        status: failed ? 502 : 200,
        headers: { 'X-Trace-ID': 'test-media-trace' },
      }),
  )
  vi.stubGlobal('fetch', fetcher)
  const { rerender } = render(<RoomPreview imageUrl="/room-assets/1" />)
  fireEvent.click(screen.getByRole('button', { name: '检查图片' }))
  await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('test-media-trace'))
  failed = false
  fireEvent.click(screen.getByRole('button', { name: '重新获取' }))
  await screen.findByRole('img', { name: '服务器已登记的房间检查图' })
  expect(screen.queryByRole('alert')).toBeNull()
  rerender(<RoomPreview imageUrl="/room-assets/2" />)
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3))
  expect((screen.getByRole('img') as HTMLImageElement).getAttribute('src')).toBe('/room-assets/2')
  expect(fetcher.mock.calls.length).toBe(3)
})
