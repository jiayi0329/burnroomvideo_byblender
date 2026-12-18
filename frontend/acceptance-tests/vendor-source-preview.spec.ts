import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'

test('已核验云端候选OBJ本地只读预览，不登记或读取生产API', async ({ page }) => {
  const path = process.env.VENDOR_SOURCE_REPORT, expected = process.env.VENDOR_SOURCE_SHA
  if (!path || !expected) throw Error('Explicit candidate report and SHA required')
  const digest = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex')
  const raw = await readFile(path)
  expect(digest(raw)).toBe(expected)
  const report = JSON.parse(raw.toString('utf8'))
  expect(report.validation_passed).toBe(true)
  expect(report.asset_registered).toBe(false)
  const files = new Map<string, Buffer>()
  for (const name of ['mesh.obj', 'mesh.mtl', 'texture1.jpg']) {
    const entry = report.validated_files.find((item: { path: string }) => item.path === name)
    expect(entry).toBeTruthy()
    const bytes = await readFile(join(dirname(path), 'source', name))
    expect(digest(bytes)).toBe(entry.sha256)
    files.set(name, bytes)
  }
  const apiRequests: string[] = [], errors: string[] = [], served: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/api/**', async route => { apiRequests.push(route.request().url()); await route.abort() })
  await page.route('**/__candidate/**', async route => {
    expect(['GET', 'HEAD']).toContain(route.request().method())
    const url = new URL(route.request().url())
    if (url.pathname === '/__candidate/metadata') {
      await route.fulfill({ json: { scene_code: report.scene_code, vertices: report.summary.vertices,
        faces: report.summary.faces, point_count: report.point_count } }); return
    }
    const name = url.pathname.slice('/__candidate/source/'.length)
    const bytes = files.get(name)
    if (!bytes) { await route.abort(); return }
    served.push(name)
    await route.fulfill({ body: bytes, contentType: name.endsWith('.jpg') ? 'image/jpeg' : 'text/plain' })
  })
  await page.goto('/candidate-preview.html')
  await expect(page.getByText(report.scene_code, { exact: true })).toBeVisible()
  const reset = page.getByRole('button', { name: '复位扫描模型视角' })
  await expect(reset).toBeEnabled({ timeout: 30000 })
  await expect(page.getByRole('alert')).toHaveCount(0)
  const canvas = page.locator('canvas')
  await expect(canvas).toBeVisible()
  await expect.poll(() => served.includes('texture1.jpg')).toBe(true)
  await page.waitForTimeout(1000)
  await page.screenshot({ path: test.info().outputPath('candidate-initial.png'), fullPage: true })
  const before = await canvas.screenshot(), box = await canvas.boundingBox()
  expect(box).toBeTruthy()
  await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2)
  await page.mouse.down()
  await page.mouse.move(box!.x + box!.width / 2 + 180, box!.y + box!.height / 2 + 60, { steps: 20 })
  await page.mouse.up(); await page.waitForTimeout(500)
  expect(before.equals(await canvas.screenshot())).toBe(false)
  await page.screenshot({ path: test.info().outputPath('candidate-rotated.png'), fullPage: true })
  await reset.click()
  expect(new Set(served)).toEqual(new Set(files.keys()))
  expect(apiRequests).toEqual([]); expect(errors).toEqual([])
  await writeFile(test.info().outputPath('preview-receipt.json'), JSON.stringify({ scope: 'local_verified_candidate_preview',
    scene_code: report.scene_code, source_report_sha256: expected, source_trace_id: report.trace_id,
    source_files_sha_verified: true, browser_obj_texture_loaded: true, orbit_verified: true,
    asset_registered: false, production_api_requests: apiRequests, visual_approved: false }, null, 2))
})
