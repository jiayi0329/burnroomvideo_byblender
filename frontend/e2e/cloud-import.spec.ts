import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'

for (const failed of [false, true]) {
  test(`离线云端导入：${failed ? '断线只查原请求' : '独立资产成功入口'}，无真实网络`, async ({ page }) => {
    const writes: string[] = [], errors: string[] = []
    const asset = 'asset-'+'b'.repeat(32)
    let importId = ''
    page.on('pageerror', error => errors.push(error.message))
    await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true } }))
    await page.route('**/api/**', async route => {
      const request = route.request(), path = new URL(request.url()).pathname
      let value: unknown
      if (request.method() === 'POST') {
        writes.push(path)
        expect(path).toBe('/api/vendor-cloud/imports')
        expect(request.postDataJSON()).toEqual({ scene_code: 'NEW-SCAN', confirmed: true })
        const key = request.headers()['idempotency-key']
        expect(key).toBeTruthy()
        importId = 'import-'+createHash('sha256').update(key).digest('hex').slice(0,32)
        if (failed) { await route.abort(); return }
        value = { import_id: importId, scene_code: 'NEW-SCAN', outcome: 'completed', asset_id: asset }
      } else if (path === '/api/vendor-cloud/options') value = { credential_configured: true, read_enabled: true, import_enabled: true }
      else if (path === '/api/vendor-cloud/scenes/page/1') value = { scenes: [{ scene_code: 'NEW-SCAN', name: '离线合成场景' }] }
      else if (path === '/api/vendor-cloud/scenes/NEW-SCAN') value = { scene_code: 'NEW-SCAN', files: ['mesh.obj','mesh.mtl','texture.jpg'], point_count: 4 }
      else if (path === `/api/vendor-cloud/imports/${importId}`) value = { import_id: importId, scene_code: 'NEW-SCAN', outcome: 'unconfirmed' }
      else if (path === '/api/room-jobs/options') value = { render_enabled: false }
      else if (path === '/api/room-jobs/sources') value = { sources: [] }
      else if (path === '/api/model-assets/options') value = { upload_enabled: false, delete_enabled: false }
      else if (path === '/api/model-assets') value = { assets: [] }
      else { await route.fulfill({ status: 404, json: { detail: { code: 'offline_route_missing' } } }); return }
      await route.fulfill({ json: value })
    })
    await page.goto('/scenes')
    const panel = page.getByRole('region', { name: '厂商云端导入' })
    await expect(panel.getByText('云端查询已就绪。')).toBeVisible()
    await panel.getByRole('button', { name: '查询云端场景', exact: true }).click()
    await panel.getByRole('button', { name: '离线合成场景 · NEW-SCAN' }).click()
    await expect(panel.getByRole('button', { name: '确认云端导入', exact: true })).toBeDisabled()
    await panel.getByRole('button', { name: '核对云端模型与点位' }).click()
    await expect(panel.getByText(/点位 4 个/)).toBeVisible()
    await panel.getByRole('checkbox').check()
    await panel.getByRole('button', { name: '确认云端导入', exact: true }).click()
    if (failed) {
      await expect(panel.getByText(/连接或本地记录异常/)).toBeVisible()
      await page.reload()
      await panel.getByRole('button', { name: '查询原云端导入' }).click()
      await expect(panel.getByText('结果待核对，禁止重试', { exact: false })).toBeVisible()
    } else {
      await expect(panel.getByRole('link', { name: '进入该扫描资产空间配置' })).toHaveAttribute('href',`/processing?asset=${asset}`)
    }
    expect(writes).toEqual(['/api/vendor-cloud/imports'])
    for (const width of [1440,390]) {
      await page.setViewportSize({ width, height: 1000 })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      await panel.screenshot({ path: test.info().outputPath(`cloud-${failed?'unconfirmed':'completed'}-${width}.png`) })
    }
    expect(errors).toEqual([])
  })
}
