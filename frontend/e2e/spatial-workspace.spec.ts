import { test, expect } from '@playwright/test'

test('离线扫描处理体验：边界草图、高度假设、关闭窗口及窄屏，不提交CPU任务', async ({ page }) => {
  const asset = 'asset-' + 'a'.repeat(32), version = 'spatial-' + 'b'.repeat(32)
  const writes: string[] = [], errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  await page.route('**/local-service/status', r => r.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', async route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (!['GET', 'HEAD'].includes(request.method())) { writes.push(path); await route.abort(); return }
    let json: unknown
    if (path === '/api/room-jobs/options') json = { render_enabled: false }
    else if (path === '/api/room-jobs/sources') json = { sources: [] }
    else if (path === '/api/model-assets/options') json = { spatial_api_available: true, spatial_context_api_available: true, cpu_obj_processing_enabled: false, scene_build: { api_available: true, static_scan_available: true, submission_enabled: false } }
    else if (path.endsWith('/spatial-versions')) json = { versions: [{ version, polygon: [[0, 0], [2, 0], [0, 2]], triangle_count: 1, outputs: [] }] }
    else if (path.endsWith('/reviews')) json = { reviews: [{ review_id: 'review-' + 'd'.repeat(32),
      height_m: 3.15, configuration: { floor_z_m: -1.3, roof_z_m: 1.85 }, counts: { interior: 1, boundary: 0, outside: 0 },
      points: [], ignition: { point_id: 'own-camera', surface_position: [.2, .2, -1.3], root_position: [.2, .2, -1.27] } }] }
    else if (path.endsWith('/spatial-points')) json = { points: [{ id: 'own-camera', position: [.2, .2, 5] }] }
    else if (path.endsWith('/scene-builds')) json = { jobs: [] }
    else if (path === `/api/model-assets/${asset}`) json = { asset_id: asset, kind: 'scan_zip', filename: 'synthetic-scan.zip', size_bytes: 100, sha256: 'c'.repeat(64), status: 'awaiting_spatial_configuration', validation: 'passed' }
    else { await route.fulfill({ status: 404, json: { detail: { code: 'test_route_missing' } } }); return }
    await route.fulfill({ json })
  })
  await page.goto(`/processing?asset=${asset}`)
  await expect(page.getByText('synthetic-scan.zip', { exact: true })).toBeVisible()
  await page.getByText('编辑房间边界与工程高度', { exact: true }).click()
  const boundary = page.getByLabel('新资产边界JSON')
  await boundary.fill('[[0,0],[2,2],[0,2],[2,0]]')
  await expect(page.locator('#boundary-feedback')).toContainText('边界存在交叉')
  await expect(page.getByRole('img', { name: '当前输入的XY边界草图' })).toHaveCount(0)
  await boundary.fill('[[0,0],[2,0],[0,2]]')
  await expect(page.getByRole('img', { name: '当前输入的XY边界草图' })).toBeVisible()
  await expect(page.locator('#boundary-feedback')).toContainText('2.000 平方米')
  await expect(page.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' })).toBeDisabled()
  await page.getByRole('button', { name: '读取点位与已保存核验' }).click()
  await page.getByLabel('起火参考扫描点').selectOption('own-camera')
  await page.getByLabel('参考地面Z', { exact: true }).fill('-1.3')
  await page.getByLabel('假设屋顶Z', { exact: true }).fill('1.85')
  await expect(page.getByLabel('空间核验提交摘要')).toContainText('3.150 米')
  await expect(page.getByRole('button', { name: '核验并保存空间上下文（CPU）' })).toBeDisabled()
  await page.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(page.getByText('当前核验记录尚无CPU构建任务。')).toBeVisible()
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    await page.screenshot({ path: test.info().outputPath(`scan-processing-${width}.png`), fullPage: true })
  }
  expect(writes).toEqual([])
  expect(errors).toEqual([])
})
