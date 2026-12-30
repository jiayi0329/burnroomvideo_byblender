import { test, expect } from '@playwright/test'

test('原始扫描从独立资产按钮进入左侧预览，不创建处理任务', async ({ page }) => {
  const id = 'asset-' + 'a'.repeat(32), writes: string[] = []
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (request.method() !== 'GET') writes.push(request.method())
    if (path.endsWith('/files/mesh.obj')) return route.fulfill({ contentType: 'text/plain', body: 'mtllib mesh.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl scan\nf 1 2 3\n' })
    if (path.endsWith('/files/mesh.mtl')) return route.fulfill({ contentType: 'text/plain', body: 'newmtl scan\nKd 0.5 0.5 0.5\nd 1\n' })
    return route.fulfill({ json: path === `/api/model-assets/${id}` ? { asset_id: id, kind: 'scan_zip', filename: 'fixture.zip', size_bytes: 100,
      sha256: 'b'.repeat(64), status: 'awaiting_spatial_configuration', validation: 'passed', summary: { obj_path: 'mesh.obj', mtl_path: 'mesh.mtl' } }
      : path.endsWith('/sources') ? { sources: [] } : {} })
  })
  await page.goto(`/workbench?asset=${id}`)
  await page.getByRole('button', { name: '查看原始扫描模型' }).click()
  await expect(page.getByText('扫描模型', { exact: true })).toBeVisible()
  await expect(page.locator('canvas')).toBeVisible()
  await expect(page.getByRole('button', { name: '下一步' })).toBeDisabled()
  expect(writes).toEqual([])
  await page.screenshot({ path: 'test-results/source-scan-preview.png', fullPage: true })
})

test('空间结果初始空白，点击后填值且不冒充实测', async ({ page }) => {
  const source = { scene_code: 'KK-EEz16cmU14', room_id: 'Room8', database_room_id: 1, layout_version_id: 1, asset_version: '20261102T025550Z-7f677509' }
  const hash = 'a'.repeat(64), job = { scene_code: source.scene_code, room_id: 'Room8', job_id: 'spatial-fixture', asset_version: source.asset_version, runtime_state: 'awaiting_visual_review', technical_complete: true, preset: 'final' }
  const writes: string[] = []
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true, spatial_context_enabled: true } }))
  await page.route('**/room-assets/**', route => route.fulfill({ status: 503, body: '' }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.method())
    return route.fulfill({ json: path.endsWith('/sources') ? { sources: [source] }
      : path.endsWith('/assets') ? { assets: [{ id: 1, kind: 'room_glb', uploaded: true, size_bytes: 100, sha256: hash }] }
        : path.endsWith('/points') ? { points: [{ device: 22, x: 1, y: 1, z: 0, review_kind: 'interior' }] }
          : path.endsWith('/options') ? {}
            : path.endsWith('/spatial-context') ? { ...source, file_job_id: job.job_id, verified: true, verification_scope: 'file_consistency_only', source: { glb_sha256: hash }, boundary: { polygon_raw_xy: [[0,0],[2,0],[2,2],[0,2]], floor_z: -1.35 }, members: { interior: [22], boundary: [] }, ignition: { device: 22, position_raw_xyz: [1,1,0] } }
              : { jobs: [job], has_more: false } })
  })
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    await page.goto('/workbench')
    if (width > 1000) {
      const before = await page.locator('.main-shell').boundingBox()
      await page.getByRole('button', { name: '展开导航' }).click()
      const after = await page.locator('.main-shell').boundingBox()
      expect(after?.x).toBe(before?.x)
      expect(after?.width).toBe(before?.width)
      await page.getByRole('button', { name: '收起导航' }).click()
      const view = await page.locator('.workbench-view').boundingBox()
      const preview = await page.locator('.workbench-view .preview').boundingBox()
      const settings = await page.getByRole('region', { name: '当前步骤设置' }).boundingBox()
      expect(Math.abs(view!.height - settings!.height)).toBeLessThan(2)
      expect(Math.abs(preview!.y - settings!.y)).toBeLessThan(2)
      expect(preview!.height).toBeGreaterThanOrEqual(640)
      const compactLabels = page.locator('.nav-compact-label')
      await expect(compactLabels).toHaveText(['场景导入', '渲染工作台', '视频结果'])
      const icons = await page.locator('.sidebar nav .nav-item > svg').evaluateAll(nodes => nodes.map(node => { const r = node.getBoundingClientRect(); return r.x + r.width / 2 }))
      expect(Math.max(...icons) - Math.min(...icons)).toBeLessThan(1)
      expect(await page.locator('.workbench-settings').evaluate(el => el.scrollHeight > el.clientHeight)).toBe(true)
      await page.locator('.workbench-settings').evaluate(el => { el.scrollTop = 200 })
      expect((await page.locator('.workbench-view').boundingBox())?.y).toBe(view?.y)
    }
    await expect(page.getByLabel('房间边界', { exact: true })).toHaveValue('')
    await expect(page.getByLabel('确认使用当前已登记房间')).toBeDisabled()
    await page.getByRole('button', { name: '一键检测', exact: true }).click()
    await expect(page.getByLabel('房间边界', { exact: true })).toHaveValue('4个顶点（已有配置）')
    await expect(page.getByLabel('工程净高', { exact: true })).toHaveValue('3.20米（工程值，非实测）')
    await expect(page.getByLabel('实测净高', { exact: true })).toHaveValue('未提供')
    await expect(page.getByLabel('确认使用当前已登记房间')).toBeEnabled()
    await page.getByRole('button', { name: '平面示意', exact: true }).click()
    await expect(page.getByRole('img', { name: '房间边界与起火参考区域' })).toBeVisible()
    await expect(page.getByText('传播路径尚未配置')).toBeVisible()
    await page.getByRole('button', { name: '三维模型', exact: true }).click()
    await expect(page.getByText('查看边界、点位与数据来源')).toHaveCount(0)
    await expect(page.getByRole('link', { name: '返回场景导入' })).toHaveCount(0)
    await page.getByText('更多检测项目', { exact: true }).click()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await page.getByRole('region', { name: '空间检查项目与结果' }).screenshot({ path: `test-results/spatial-summary-${width}.png` })
    await page.screenshot({ path: `test-results/workbench-balanced-${width}.png`, fullPage: true })
  }
  expect(writes).toEqual([])
})

test('受控登记明确确认一次后进入独立资产配置，不启动构建', async ({ page }) => {
  const id = 'import-' + 'a'.repeat(32), version = 'scan-' + 'b'.repeat(32), asset = 'asset-' + 'd'.repeat(32), sha = 'c'.repeat(64)
  let registered = false
  const posts: string[] = []
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (request.method() === 'POST') {
      posts.push(path)
      if (!path.endsWith('/processing-target')) return route.fulfill({ status: 403, json: {} })
      registered = true
      return route.fulfill({ status: 201, json: { import_id: id, version_id: version, manifest_sha256: sha, asset_id: asset, state: 'ready', creates_render_task: false, render_enabled: false } })
    }
    return route.fulfill({ json: path.endsWith('/processing-target')
      ? { import_id: id, version_id: version, manifest_sha256: sha, state: registered ? 'ready' : 'registration_required', asset_id: registered ? asset : null, creates_asset: false, render_enabled: false, registration_enabled: true }
      : path.endsWith('/sources') ? { sources: [] }
        : path.endsWith('/spatial-versions') ? { versions: [] }
          : path.endsWith('/scene-builds') ? { jobs: [] }
            : path === `/api/model-assets/${asset}` ? { asset_id: asset, kind: 'scan_zip', filename: 'TEST-scan.zip', size_bytes: 100, sha256: sha, status: 'awaiting_spatial_configuration', validation: 'passed' }
              : path === '/api/model-assets/options' ? { spatial_api_available: true, cpu_obj_processing_enabled: false, scene_build: { api_available: true, submission_enabled: false } } : {} })
  })
  await page.goto(`/workbench?import=${id}&scan_version=${version}`)
  await expect(page.getByRole('button', { name: '确认登记处理资产' })).toBeDisabled()
  await page.getByLabel('确认将此导入版本登记为可处理资产').check()
  await page.getByRole('button', { name: '确认登记处理资产' }).click()
  await page.getByRole('link', { name: '打开该资产的空间配置' }).click()
  await expect(page.getByText('尚未保存房间边界')).toBeVisible()
  await expect(page.getByText('尚无房间构建任务')).toBeVisible()
  expect(posts).toEqual([`/api/vendor-cloud/v2/imports/${id}/processing-target`])
  await page.screenshot({ path: 'test-results/processing-registration.png', fullPage: true })
})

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
    await expect(page.getByRole('button', { name: '生成视频', exact: true })).toBeDisabled()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await page.screenshot({ path: `test-results/workbench-${width}.png`, fullPage: true })
  }
})
