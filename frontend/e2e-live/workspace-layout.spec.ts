import { test, expect } from '@playwright/test'

test('真实只读工作区：四页流程、表单字号及桌面窄屏布局', async ({ page }) => {
  const writes: string[] = [], errors: string[] = []
  page.on('request', r => {
    if (new URL(r.url()).pathname.startsWith('/api/') && !['GET', 'HEAD'].includes(r.method())) writes.push(r.method())
  })
  page.on('pageerror', e => errors.push(e.message))
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    for (const route of ['/scenes', '/processing', '/simulation', '/results']) {
      await page.goto(route)
      await expect(page.locator('.connection')).toContainText('真实服务已连接', { timeout: 20000 })
      await expect(page.getByRole('navigation', { name: '业务步骤' })).toBeVisible()
      await expect(page.locator('.workflow-guide [aria-current="step"]')).toHaveCount(1)
      await expect(page.locator('main h1')).toBeVisible()
      if (route === '/scenes') {
        await expect(page.getByText('资产接口已连接；当前上传窗口关闭，仅可查询已有资产。')).toBeVisible()
        expect(await page.getByLabel('选择扫描ZIP或GLB').evaluate(el => getComputedStyle(el).fontSize)).toBe('14px')
        expect(await page.locator('#model-import h2').evaluate(el => getComputedStyle(el).fontSize)).toBe('18px')
      }
      if (route === '/processing') {
        await expect(page.getByText('未提供核验结果')).toBeVisible()
        await expect(page.getByRole('img', { name: '已核验Room8边界与真实点位' })).toBeVisible({ timeout: 20000 })
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
      await page.screenshot({ path: test.info().outputPath(`${route.slice(1)}-${width}.png`), fullPage: true })
    }
  }
  expect(writes).toEqual([])
  expect(errors).toEqual([])
})
