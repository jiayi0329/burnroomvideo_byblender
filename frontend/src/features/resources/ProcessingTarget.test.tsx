import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ProcessingTarget } from './ProcessingTarget'
const id = 'import-' + 'a'.repeat(32), version = 'scan-' + 'b'.repeat(32)
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
it('未登记时明确阻塞，不伪造可处理链接', async () => {
  const fetcher = vi.fn(async () => new Response(JSON.stringify({ import_id: id, version_id: version, state: 'registration_required', asset_id: null, creates_asset: false, render_enabled: false })))
  vi.stubGlobal('fetch', fetcher)
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  await screen.findByText(/扫描文件已导入，但尚未登记/)
  expect(screen.queryByRole('link')).toBeNull()
  expect(fetcher).toHaveBeenCalledTimes(1)
})
it('版本错配时拒绝打开任何资产', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ import_id: id, version_id: 'scan-' + 'c'.repeat(32), state: 'ready', asset_id: 'asset-' + 'd'.repeat(32), creates_asset: false, render_enabled: false }))))
  render(<MemoryRouter><ProcessingTarget importId={id} version={version} configured /></MemoryRouter>)
  await screen.findByRole('alert')
  expect(screen.queryByRole('link')).toBeNull()
})
