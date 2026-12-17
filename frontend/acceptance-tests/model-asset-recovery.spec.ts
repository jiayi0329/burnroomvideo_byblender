import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'

test('原任务只读恢复、下载SHA、真实模型预览及刷新', async ({ page, request }) => {
  const asset = 'asset-55ef3afffaee10af06ca7e0411e1f0af'
  const job = 'build-7a7a91d09374a5ebf277d42c6d89391d'
  const base = `/api/model-assets/${asset}/scene-builds/${job}`
  const writes: string[] = [], errors: string[] = [], requests: object[] = []
  page.on('request', r => {
    if (new URL(r.url()).pathname.startsWith('/api/') && !['GET', 'HEAD'].includes(r.method())) writes.push(r.method() + ' ' + new URL(r.url()).pathname)
  })
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => {
    if (new URL(r.url()).pathname.startsWith('/api/model-assets')) requests.push({ path: new URL(r.url()).pathname,
      status: r.status(), trace_id: r.headers()['x-trace-id'], request_id: r.headers()['x-request-id'] })
  })
  const response = await request.get(base)
  expect(response.status()).toBe(200)
  const original = await response.json()
  expect(original.job_id).toBe(job)
  expect(original.state).toBe('awaiting_visual_review')
  expect(original.technical_complete).toBe(true)
  const reportResponse = await request.get(base + '/report')
  expect(reportResponse.status()).toBe(200)
  const report = await reportResponse.json()
  expect(report.gpu_render_used).toBe(false)
  expect(report.rendered_frames).toBe(0)
  const options = await (await request.get('/api/model-assets/options')).json()
  expect(options.scene_build.submission_enabled).toBe(false)
  await page.goto(`/processing?asset=${asset}`)
  async function restore() {
    const review = page.locator('.spatial-review')
    await review.getByRole('button', { name: '读取点位与已保存核验' }).click()
    const panel = review.locator('.scene-build')
    await panel.getByRole('button', { name: '查询CPU构建任务' }).click()
    await expect(panel.getByText(job, { exact: true })).toBeVisible()
    await expect(panel.getByRole('button', { name: '确认并提交CPU场景构建' })).toBeDisabled()
    return panel
  }
  let panel = await restore()
  for (const output of report.outputs) {
    const pending = page.waitForEvent('download')
    await panel.getByRole('link', { name: output.file, exact: true }).click()
    const download = await pending, file = test.info().outputPath(output.file)
    await download.saveAs(file)
    const raw = await readFile(file)
    expect(raw.length).toBe(output.size_bytes)
    expect(createHash('sha256').update(raw).digest('hex')).toBe(output.sha256)
  }
  const pending = page.waitForEvent('download')
  await panel.getByRole('link', { name: '下载CPU构建报告' }).click()
  const download = await pending, reportPath = test.info().outputPath('build-report.json')
  await download.saveAs(reportPath)
  expect(JSON.parse(await readFile(reportPath, 'utf8'))).toEqual(report)
  await panel.getByRole('button', { name: '查看派生GLB预览' }).click()
  await expect(panel.locator('canvas')).toBeVisible({ timeout: 30000 })
  await expect(panel.getByRole('button', { name: '视角复位' })).toBeEnabled({ timeout: 30000 })
  await panel.screenshot({ path: test.info().outputPath('derived-model.png') })
  await page.reload()
  panel = await restore()
  await expect(panel.getByRole('link', { name: 'scene.blend', exact: true })).toBeVisible()
  expect((await (await request.get(base)).json()).job_id).toBe(job)
  expect(writes).toEqual([])
  expect(errors).toEqual([])
  await writeFile(test.info().outputPath('readonly-receipt.json'), JSON.stringify({
    scope: 'existing_cpu_task_readonly_recovery', asset_id: asset, job_id: job,
    downloads_sha_verified: true, preview_loaded: true, refresh_restored: true,
    writes, requests, visual_approved: false, new_build_started: false,
  }, null, 2))
})
