import { test, expect } from '@playwright/test'

test('视频结果：任务筛选、真实进度、失败详情及手机布局，无写请求', async ({ page }) => {
  const scene = 'TEST', id = '20261223T010000Z_b', failed = '20261222T010000Z_a'
  const writes: string[] = []
  const task = (job: string) => ({ scene_code: scene, room_id: 'Room8', job_id: job, asset_version: 'asset-v1', runtime_state: job === id ? 'rendering' : 'failed', completed_frames: 32, total_frames: 432, total_seconds: 50, error_code: job === failed ? 'render_failed' : null })
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.method())
    if (path.endsWith('/options')) return route.fulfill({ json: {} })
    if (path.endsWith('/sources')) return route.fulfill({ json: { sources: [] } })
    if (path === '/api/room-jobs') return route.fulfill({ json: { jobs: [task(id), task(failed)], has_more: false } })
    if (path.endsWith('/report')) {
      const job = path.split('/').at(-2)!
      return route.fulfill({ json: { schema_version: 1, identity: { scene_code: scene, room_id: 'Room8', job_id: job, asset_version: 'asset-v1' },
        configuration: { configuration_sha256: 'a'.repeat(64) }, runtime: { state: task(job).runtime_state, completed_frames: 32, total_frames: 432, elapsed_seconds: 50 },
        technical: { status: 'not_completed', checks: {} }, human_review: { status: 'not_recorded', identity_authenticated: false }, video: { status: 'not_ready', url: null },
        resources: { status: 'not_recorded' }, failure: job === failed ? { code: 'render_failed', message: 'Stopped' } : null,
        trace: { submission: {}, report_request: {} }, operations: { available: false, truncated: false, events: [] } } })
    }
    return route.fulfill({ json: task(path.split('/').at(-1)!) })
  })
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    await page.goto(`/results?scene=${scene}&job=${id}`)
    await expect(page.getByRole('heading', { name: '视频结果', level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar', { name: '真实渲染帧进度' })).toHaveAttribute('value', '32')
    const list = page.getByRole('complementary', { name: '视频任务列表' })
    if (width > 1000) {
      const sidebar = await list.boundingBox()
      const video = await page.locator('.video-results-main').boundingBox()
      expect(video!.x + video!.width).toBeLessThan(sidebar!.x)
      const side = await page.locator('.video-results-side').boundingBox()
      expect(Math.abs(video!.height - side!.height)).toBeLessThan(2)
      await expect(page.locator('.video-results-side').getByText('查看本次配置', { exact: true })).toBeVisible()
      await expect(page.locator('.video-results-main details')).toHaveCount(0)
    }
    await expect(list.getByText('失败', { exact: true })).toBeVisible()
    await page.getByLabel('任务状态').selectOption('active')
    await expect(list.getByText('失败', { exact: true })).toHaveCount(0)
    await page.getByLabel('任务状态').selectOption('failed')
    await list.getByRole('button', { name: /失败/ }).click()
    await expect(page.getByText('渲染执行失败，请查看错误详情。')).toBeVisible()
    await expect(page.getByRole('link', { name: '下载已有视频' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: /重试|取消|暂停/ })).toHaveCount(0)
    await page.getByText('错误详情与更多信息', { exact: true }).click()
    await expect(page.getByText(`任务编号：${failed}`)).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await page.screenshot({ path: `test-results/results-${width}.png`, fullPage: true })
  }
  expect(writes).toEqual([])
})
