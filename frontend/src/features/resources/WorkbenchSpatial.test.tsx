import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { WorkbenchSpatial } from './WorkbenchSpatial'
import { recorder } from '@/lib/telemetry/operations'

const id = 'asset-' + 'a'.repeat(32)
const asset = { asset_id: id, kind: 'scan_zip', filename: 'scan.zip', size_bytes: 100, sha256: 'b'.repeat(64), status: 'awaiting_spatial_configuration', validation: 'passed' }
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })
function service(jobs: unknown[] = [], record: unknown = asset) {
  const fetcher = vi.fn(async (path: string, _init?: RequestInit) => new Response(JSON.stringify(
    path.endsWith('/options') ? { spatial_api_available: true, spatial_context_api_available: true, cpu_obj_processing_enabled: false, scene_build: { api_available: true, submission_enabled: false } }
      : path.endsWith('/spatial-versions') ? { versions: [] }
        : path.endsWith('/scene-builds') ? { jobs } : record,
  ), { status: 200, headers: { 'Content-Type': 'application/json' } }))
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}
it('读取独立配置与真实构建状态，刷新记录操作且只发送GET', async () => {
  const fetcher = service([{ job_id: 'build-1', state: 'awaiting_visual_review', technical_complete: true, version: 'spatial-' + 'c'.repeat(32) }])
  const log = vi.spyOn(recorder, 'record')
  render(<WorkbenchSpatial assetId={id} configured />)
  await screen.findByText('技术处理完成，待人工检查')
  expect(screen.getByText('尚未保存房间边界')).toBeTruthy()
  expect(screen.getByRole('link', { name: '下载处理报告' }).getAttribute('href')).toContain(`/${id}/scene-builds/build-1/report`)
  fireEvent.click(screen.getByRole('button', { name: '刷新空间配置与处理状态' }))
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(8))
  expect(log).toHaveBeenCalledWith('resource_refresh', expect.any(Function))
  expect(fetcher.mock.calls.every(call => !('method' in (call[1] ?? {})))).toBe(true)
})
it('完整扫描构建不冒充房间处理完成，编辑表单默认折叠', async () => {
  service([{ job_id: 'build-static', mode: 'static_scan', state: 'awaiting_visual_review', technical_complete: true }])
  render(<WorkbenchSpatial assetId={id} configured />)
  await screen.findByText('尚无房间构建任务')
  expect(screen.queryByLabelText('新资产边界JSON')).toBeNull()
  expect(screen.queryByText('技术处理完成，待人工检查')).toBeNull()
})
it('无服务或无效ID不调用接口，失败不显示成功状态', async () => {
  const fetcher = service()
  const view = render(<WorkbenchSpatial assetId="bad" configured={false} />)
  expect(fetcher).not.toHaveBeenCalled()
  view.rerender(<WorkbenchSpatial assetId="bad" configured />)
  await screen.findByRole('alert')
  expect(fetcher).not.toHaveBeenCalled()
  expect(screen.queryByText('尚无房间构建任务')).toBeNull()
})
it('资产切换后丢弃前一个资产的迟到响应', async () => {
  let resolveOld!: (r: Response) => void
  vi.stubGlobal('fetch', vi.fn((path: string) => path.endsWith('/options')
    ? Promise.resolve(new Response('{}')) : new Promise<Response>(resolve => { resolveOld = resolve })) )
  const view = render(<WorkbenchSpatial assetId={id} configured />)
  view.rerender(<WorkbenchSpatial assetId="bad" configured />)
  await screen.findByRole('alert')
  resolveOld(new Response(JSON.stringify(asset)))
  await waitFor(() => expect(screen.queryByText('scan.zip')).toBeNull())
})

it('派生房间模型只有报告指纹与列表匹配才回填左侧', async () => {
  const job = { job_id: 'build-' + 'd'.repeat(32), asset_id: id, mode: 'room_derived', state: 'awaiting_visual_review', technical_complete: true,
    outputs: [{ file: 'scene.glb', sha256: 'e'.repeat(64), size_bytes: 123 }] }
  const fetcher = service([job])
  const base = fetcher.getMockImplementation()!
  fetcher.mockImplementation((path, init) => path.endsWith('/report') ? Promise.resolve(new Response(JSON.stringify({ outputs: job.outputs }))) : base(path, init))
  const preview = vi.fn()
  render(<WorkbenchSpatial assetId={id} configured onPreview={preview} />)
  await screen.findByText('技术处理完成，待人工检查')
  fireEvent.click(screen.getByRole('button', { name: '在左侧查看房间模型' }))
  await waitFor(() => expect(preview).toHaveBeenCalledWith(`/api/model-assets/${id}/scene-builds/${job.job_id}/files/scene.glb`))
  expect(screen.getByRole('link', { name: '下载GLB模型' }).getAttribute('href')).toBe(`/api/model-assets/${id}/scene-builds/${job.job_id}/files/scene.glb`)
})

it('报告与列表指纹不一致禁止回填', async () => {
  const job = { job_id: 'build-' + 'd'.repeat(32), asset_id: id, mode: 'room_derived', state: 'awaiting_visual_review', technical_complete: true,
    outputs: [{ file: 'scene.glb', sha256: 'e'.repeat(64), size_bytes: 123 }] }
  const fetcher = service([job]), base = fetcher.getMockImplementation()!
  fetcher.mockImplementation((path, init) => path.endsWith('/report') ? Promise.resolve(new Response(JSON.stringify({ outputs: [{ ...job.outputs[0], sha256: 'f'.repeat(64) }] }))) : base(path, init))
  const preview = vi.fn()
  render(<WorkbenchSpatial assetId={id} configured onPreview={preview} />)
  await screen.findByText('技术处理完成，待人工检查')
  fireEvent.click(screen.getByRole('button', { name: '在左侧查看房间模型' }))
  await screen.findByRole('alert')
  expect(preview.mock.calls.every(call => call[0] === undefined)).toBe(true)
  expect(screen.queryByRole('link', { name: '下载GLB模型' })).toBeNull()
})

it('原始扫描预览绑定当前资产文件，不提交构建或借用Room8', async () => {
  const fetcher = service([], { ...asset, summary: { obj_path: 'scan/mesh.obj', mtl_path: 'scan/mesh.mtl' } })
  const preview = vi.fn(), log = vi.spyOn(recorder, 'record')
  render(<WorkbenchSpatial assetId={id} configured onSourcePreview={preview} />)
  fireEvent.click(await screen.findByRole('button', { name: '查看原始扫描模型' }))
  expect(preview).toHaveBeenCalledWith({ objUrl: `/api/model-assets/${id}/files/scan/mesh.obj`, mtlUrl: `/api/model-assets/${id}/files/scan/mesh.mtl` })
  expect(log).toHaveBeenCalledWith('resource_select', expect.any(Function))
  expect(fetcher.mock.calls.every(call => !call[1]?.method)).toBe(true)
})
