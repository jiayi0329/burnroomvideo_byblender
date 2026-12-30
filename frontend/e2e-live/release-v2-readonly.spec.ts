import { test, expect } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('**/api/**', route => {
    if (!['GET', 'HEAD'].includes(route.request().method())) return route.abort('blockedbyclient')
    return route.continue()
  })
})

test('真实发布后：新导入页保持关闭，不发起厂商下载', async ({ page, request }) => {
  const status = await (await request.get('/local-service/status')).json()
  expect(status.read_only).toBe(true)
  expect(status.cloud_import_enabled).toBe(false)
  await page.goto('/scenes')
  await expect(page.getByRole('heading', { name: '导入云端模型', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '查询场景', exact: true })).toBeDisabled()
  await page.screenshot({ path: test.info().outputPath('scene-import-closed.png'), fullPage: true })
})

test('真实发布后：空间配置点击读取，保持工程假设标注', async ({ page }) => {
  await test.step('打开工作台', () => page.goto('/workbench', { waitUntil: 'domcontentloaded' }))
  await test.step('结果初始空白', () => expect(page.getByLabel('参考地面高度', { exact: true })).toHaveValue(''))
  await test.step('点击读取', () => page.getByRole('button', { name: '一键检测', exact: true }).click())
  await expect(page.getByLabel('房间边界', { exact: true })).toHaveValue('11个顶点（已有配置）')
  await expect(page.getByLabel('工程屋顶高度', { exact: true })).toHaveValue('1.85米（视频预设，非实测）')
  await expect(page.getByLabel('火源低位落点／穿模', { exact: true })).toHaveValue('本次未检测')
  await page.screenshot({ path: test.info().outputPath('workbench-space.png'), fullPage: true })
})

test('真实发布后：V15报告、视频元数据与Range仍可用', async ({ page, request }) => {
  const id = '20261213T144225Z_06ab5751'
  const query = '?scene_code=KK-EEz16cmU14&room_id=Room8'
  const response = await request.get(`/api/room-jobs/${id}/report${query}`)
  expect(response.status()).toBe(200)
  const report = await response.json()
  expect(report.identity.job_id).toBe(id)
  expect(report.video.status).toBe('verified')
  const head = await request.head(report.video.url)
  expect(head.status()).toBe(200)
  const range = await request.get(report.video.url, { headers: { Range: 'bytes=0-0' } })
  expect(range.status()).toBe(206)
  expect((await range.body()).length).toBe(1)
  await page.goto(`/results?scene=KK-EEz16cmU14&job=${id}`)
  const video = page.getByLabel('归档任务视频')
  await expect(video).toBeVisible()
  await expect.poll(() => video.evaluate(node => (node as HTMLVideoElement).duration)).toBe(18)
  await expect(page.getByRole('link', { name: '下载已有视频', exact: true })).toBeVisible()
  await page.screenshot({ path: test.info().outputPath('v15-result.png'), fullPage: true })
})
