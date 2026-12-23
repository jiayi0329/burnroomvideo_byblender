import { test, expect } from '@playwright/test'

test('导入版本尚无处理登记时明确阻塞，不能借用Room8', async ({ page }) => {
  const id = 'import-' + 'a'.repeat(32), version = 'scan-' + 'b'.repeat(32)
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    return route.fulfill({ json: path.endsWith('/sources') ? { sources: [] } : path.endsWith('/processing-target')
      ? { import_id: id, version_id: version, state: 'registration_required', asset_id: null, creates_asset: false, render_enabled: false } : {} })
  })
  await page.goto(`/workbench?import=${id}&scan_version=${version}`)
  await expect(page.getByText(/扫描文件已导入，但尚未登记/)).toBeVisible()
  await expect(page.getByRole('button', { name: '下一步' })).toBeDisabled()
  await expect(page.getByRole('link', { name: '打开该资产的空间配置' })).toHaveCount(0)
})

test('独立资产显示真实接口契约下的配置和任务状态，不自动POST', async ({ page }) => {
  const id = 'asset-' + 'a'.repeat(32)
  const writes: string[] = []
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (request.method() !== 'GET') writes.push(request.method())
    const data = path === '/api/room-jobs/options' ? {} : path === '/api/room-jobs/sources' ? { sources: [] }
      : path === '/api/model-assets/options' ? { spatial_api_available: true, scene_build: { api_available: true, submission_enabled: false } }
        : path.endsWith('/spatial-versions') ? { versions: [] }
          : path.endsWith('/scene-builds') ? { jobs: [{ job_id: 'build-demo', state: 'preparing', technical_complete: false }] }
            : { asset_id: id, kind: 'scan_zip', filename: 'scan.zip', size_bytes: 100, sha256: 'b'.repeat(64), status: 'awaiting_spatial_configuration', validation: 'passed' }
    return route.fulfill({ json: data })
  })
  await page.setViewportSize({ width: 390, height: 900 })
  await page.goto(`/workbench?asset=${id}`)
  await expect(page.getByText('正在构建房间模型', { exact: true })).toBeVisible()
  await expect(page.getByText('尚未保存房间边界')).toBeVisible()
  await expect(page.getByRole('button', { name: '下一步' })).toBeDisabled()
  await expect(page.getByLabel('新资产边界JSON')).toHaveCount(0)
  expect(writes).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  await page.screenshot({ path: 'test-results/workbench-spatial-mobile.png', fullPage: true })
})

test('视频控件展示但禁用，桌面和窄屏无横向溢出', async ({ page }) => {
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    await page.goto('/workbench?step=video')
    await expect(page.getByRole('heading', { name: '火灾处理与渲染工作台' })).toBeVisible()
    await expect(page.getByRole('radio', { name: '跟踪镜头' })).toBeDisabled()
    await expect(page.getByLabel('自由时长（秒）')).toHaveValue('18')
    await expect(page.getByLabel('切镜时间（秒）')).toBeDisabled()
    await expect(page.getByRole('button', { name: '确认配置并提交渲染' })).toBeDisabled()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await page.screenshot({ path: `test-results/workbench-${width}.png`, fullPage: true })
  }
})
