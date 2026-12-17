import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, writeFile, readdir } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { assertOpenWindow } from '../local/asset-acceptance-guard'

test('获批有限真实资产窗口：两份输入、单次空间处理与CPU构建、预览下载', async ({ page, request }) => {
  const path = process.env.ASSET_ACCEPTANCE_PLAN, expected = process.env.ASSET_ACCEPTANCE_PLAN_SHA
  if (!path || !expected) throw Error('Explicit approved window plan required')
  const digest = (raw: Buffer) => createHash('sha256').update(raw).digest('hex')
  const raw = await readFile(path)
  expect(digest(raw)).toBe(expected)
  const plan = JSON.parse(raw.toString('utf8')), folder = dirname(path)
  const scopeRaw = await readFile(resolve(folder, 'browser-scope.json'))
  expect(digest(scopeRaw)).toBe(plan.materials['browser-scope.json'])
  const scope = JSON.parse(scopeRaw.toString('utf8'))
  assertOpenWindow(scope, JSON.parse(await readFile(scope.window_receipt, 'utf8')), expected)
  const ids = scope.ids, base = `/api/model-assets/${ids.scan}`, versionBase = `${base}/spatial-versions/${ids.spatial}`
  const errors: string[] = [], writes: object[] = [], requests: object[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => {
    if (new URL(r.url()).pathname.startsWith('/api/model-assets')) requests.push({ path: new URL(r.url()).pathname, status: r.status(), trace_id: r.headers()['x-trace-id'], request_id: r.headers()['x-request-id'] })
  })
  page.on('request', r => {
    if (new URL(r.url()).pathname.startsWith('/api/') && !['GET', 'HEAD'].includes(r.method())) writes.push({ method: r.method(), path: new URL(r.url()).pathname })
  })
  const initial = await (await request.get('/api/model-assets')).json()
  expect(initial.assets.some((a: { asset_id: string }) => [ids.scan, ids.glb].includes(a.asset_id))).toBe(false)
  for (const id of [ids.scan, ids.glb]) expect((await request.get(`/api/model-assets/${id}`)).status()).toBe(404)
  const renderOptions = await (await request.get('/api/room-jobs/options')).json()
  expect(renderOptions.render_enabled).toBe(false)
  const options = await (await request.get('/api/model-assets/options')).json()
  expect(options.upload_enabled).toBe(true)
  expect(options.cpu_obj_processing_enabled).toBe(true)
  expect(options.scene_build.submission_enabled).toBe(true)
  await page.goto('/scenes')
  async function seedUpload(kind: 'scan' | 'glb') {
    const payload = scope.payloads[kind]
    await page.evaluate(({ key, asset_id, payload }) => {
      if (localStorage.getItem('burnscape.model-upload.v1')) throw Error('Unexpected pending upload; do not replace')
      localStorage.setItem('burnscape.model-upload.v1', JSON.stringify({ key, asset_id, payload: { filename: payload.filename, kind: payload.kind, size_bytes: payload.size_bytes, sha256: payload.sha256 } }))
    }, { key: scope.keys[kind], asset_id: ids[kind], payload })
    const input = scope.inputs[payload.filename]
    expect(digest(await readFile(input.path))).toBe(input.sha256)
    await page.getByLabel('选择扫描ZIP或GLB').setInputFiles(input.path)
    await page.getByRole('button', { name: '上传并校验模型' }).click()
    await expect(page.locator('#model-import .source-row').filter({ hasText: ids[kind] })).toBeVisible()
    await expect(page.getByRole('link', { name: '下载上传原文件' })).toBeVisible()
    const pending = page.waitForEvent('download')
    await page.getByRole('link', { name: '下载上传原文件' }).click()
    const download = await pending, output = test.info().outputPath(payload.filename)
    await download.saveAs(output)
    expect(digest(await readFile(output))).toBe(input.sha256)
    await expect(page.locator('#model-import canvas')).toBeVisible({ timeout: 30000 })
    await page.screenshot({ path: test.info().outputPath(kind + '-uploaded.png'), fullPage: true })
  }
  await expect(page.getByLabel('选择扫描ZIP或GLB')).toBeEnabled()
  await seedUpload('scan')
  await seedUpload('glb')
  await page.goto(`/processing?asset=${ids.scan}`)
  await page.getByLabel('新资产边界JSON').fill(JSON.stringify(scope.boundary.polygon))
  await expect(page.getByRole('img', { name: '当前输入的XY边界草图' })).toBeVisible()
  await page.getByRole('checkbox', { name: /我已核对该模型以米为单位/ }).check()
  await page.getByRole('button', { name: '校验边界并预检裁切（CPU）' }).click()
  await expect(page.getByText(/CPU裁切预检完成/)).toBeVisible({ timeout: 300000 })
  await page.evaluate(({ slot, key, body }) => {
    if (localStorage.getItem(slot)) throw Error('Unexpected pending spatial key')
    localStorage.setItem(slot, JSON.stringify({ key, body }))
  }, { slot: `burnscape.spatial.pending.${ids.scan}`, key: scope.keys.spatial, body: JSON.stringify({ polygon: scope.boundary.polygon, coordinate_basis: 'raw_obj_xy', units: 'metres', confirmed: true }) })
  await page.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' }).click()
  await expect(page.getByRole('link', { name: '下载处理报告', exact: true })).toBeVisible({ timeout: 300000 })
  const reviewPanel = page.locator('.spatial-review')
  await reviewPanel.getByRole('button', { name: '读取点位与已保存核验' }).click()
  await reviewPanel.getByLabel('起火参考扫描点').selectOption(scope.context.ignition_point_id)
  await reviewPanel.getByLabel('参考地面Z', { exact: true }).fill(String(scope.context.floor_z_m))
  await reviewPanel.getByLabel('假设屋顶Z', { exact: true }).fill(String(scope.context.roof_z_m))
  await reviewPanel.getByLabel('边界判定容差', { exact: true }).fill(String(scope.context.boundary_tolerance_m))
  await page.evaluate(({ slot, key, body }) => {
    if (localStorage.getItem(slot)) throw Error('Unexpected pending review key')
    localStorage.setItem(slot, JSON.stringify({ key, body }))
  }, { slot: `burnscape.spatial.review.pending.${ids.scan}.${ids.spatial}`, key: scope.keys.review,
    body: JSON.stringify({ confirmed: true, height_basis: 'engineering_assumption', floor_z_m: scope.context.floor_z_m, roof_z_m: scope.context.roof_z_m, boundary_tolerance_m: scope.context.boundary_tolerance_m, ignition_point_id: scope.context.ignition_point_id }) })
  await reviewPanel.getByRole('checkbox', { name: /我已核对本资产坐标/ }).check()
  await reviewPanel.getByRole('button', { name: '核验并保存空间上下文（CPU）' }).click()
  await expect(reviewPanel.getByRole('link', { name: '下载空间核验报告' })).toBeVisible({ timeout: 300000 })
  const contextResponse = await (await request.get(`${versionBase}/reviews/${ids.review}`)).json()
  expect(contextResponse.ignition.point_id).toBe(scope.context.ignition_point_id)
  expect(contextResponse.height_is_measured).toBe(false)
  expect(contextResponse.render_enabled).toBe(false)
  const cpuPanel = reviewPanel.locator('.scene-build')
  await cpuPanel.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(cpuPanel.getByText('当前核验记录尚无CPU构建任务。', { exact: true })).toBeVisible()
  const existing = await (await request.get(`${base}/scene-builds`)).json()
  expect(existing.jobs).toHaveLength(0)
  await page.evaluate(({ slot, key, body }) => {
    if (localStorage.getItem(slot)) throw Error('Unexpected pending build key')
    localStorage.setItem(slot, JSON.stringify({ key, body }))
  }, { slot: `burnscape.scene.build.${ids.scan}.${ids.spatial}.${ids.review}`, key: scope.keys.build, body: JSON.stringify({ version: ids.spatial, review_id: ids.review, confirmed: true }) })
  await cpuPanel.getByRole('checkbox', { name: /确认仅为此空间版本/ }).check()
  // Observe the single submission itself; a transient UI message is not a task receipt.
  const submittedResponse = page.waitForResponse(r =>
    new URL(r.url()).pathname === `${base}/scene-builds` && r.request().method() === 'POST')
  await cpuPanel.getByRole('button', { name: '确认并提交CPU场景构建' }).click()
  const submitted = await submittedResponse
  expect(submitted.ok()).toBe(true)
  const submittedJob = await submitted.json()
  expect(submittedJob.job_id).toBe(ids.build)
  await writeFile(test.info().outputPath('cpu-submission-receipt.json'), JSON.stringify({
    job_id: submittedJob.job_id, status: submitted.status(),
    trace_id: submitted.headers()['x-trace-id'], request_id: submitted.headers()['x-request-id'],
    automatic_retry: false,
  }, null, 2))
  const deadline = Date.now() + 650000
  let complete = false
  while (Date.now() < deadline) {
    const response = await request.get(`${base}/scene-builds/${ids.build}`)
    expect(response.status()).toBe(200)
    const job = await response.json()
    if (['failed', 'interrupted', 'unknown'].includes(job.state)) throw Error('CPU task stopped; preserve evidence, no retry')
    if (job.state === 'awaiting_visual_review') { expect(job.technical_complete).toBe(true);complete = true;break }
    await page.waitForTimeout(1000)
  }
  expect(complete).toBe(true)
  await expect(cpuPanel.getByRole('link', { name: '下载CPU构建报告' })).toBeVisible({ timeout: 10000 })
  const report = await (await request.get(`${base}/scene-builds/${ids.build}/report`)).json()
  expect(report.asset_id).toBe(ids.scan)
  expect(report.request.version).toBe(ids.spatial)
  expect(report.request.review_id).toBe(ids.review)
  expect(report.rendered_frames).toBe(0)
  expect(report.gpu_render_used).toBe(false)
  for (const output of report.outputs) {
    const pending = page.waitForEvent('download')
    await cpuPanel.getByRole('link', { name: output.file, exact: true }).click()
    const download = await pending, file = test.info().outputPath(output.file)
    await download.saveAs(file)
    const bytes = await readFile(file)
    expect(bytes.length).toBe(output.size_bytes)
    expect(digest(bytes)).toBe(output.sha256)
  }
  const reportDownloadEvent = page.waitForEvent('download')
  await cpuPanel.getByRole('link', { name: '下载CPU构建报告' }).click()
  const reportDownload = await reportDownloadEvent, reportPath = test.info().outputPath('build-report.json')
  await reportDownload.saveAs(reportPath)
  expect(JSON.parse(await readFile(reportPath, 'utf8')).configuration_signature).toBe(report.configuration_signature)
  await cpuPanel.getByRole('button', { name: '查看派生GLB预览' }).click()
  await expect(cpuPanel.locator('canvas')).toBeVisible({ timeout: 30000 })
  await page.screenshot({ path: test.info().outputPath('derived-scan-glb.png'), fullPage: true })
  await page.reload()
  const restored = page.locator('.spatial-review .scene-build')
  await page.getByRole('button', { name: '读取点位与已保存核验' }).click()
  await restored.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(restored.getByRole('link', { name: 'scene.blend', exact: true })).toBeVisible()
  await page.goto('/scenes')
  await page.locator('#model-import .source-row').filter({ hasText: ids.glb }).click()
  await page.getByRole('checkbox', { name: /确认移除该上传资产登记/ }).check()
  await page.getByRole('button', { name: '移除上传资产' }).click()
  await expect(page.locator('#model-import .source-row').filter({ hasText: ids.glb })).toHaveCount(0)
  const final = await (await request.get('/api/model-assets')).json()
  expect(final.assets.some((a: { asset_id: string }) => a.asset_id === ids.scan)).toBe(true)
  for (const prior of initial.assets) expect(final.assets.some((a: { asset_id: string }) => a.asset_id === prior.asset_id)).toBe(true)
  expect((await (await request.get('/api/room-jobs/options')).json()).render_enabled).toBe(false)
  expect(writes).toHaveLength(9)
  expect(await readdir(scope.ledger_directory)).toHaveLength(9)
  expect(errors).toEqual([])
  await writeFile(resolve(folder, 'browser-receipt.json'), JSON.stringify({ window_id: plan.window_id, plan_sha256: expected, technical_workflow_passed: true,
    visual_approved: false, spatial_approved: false, ids, writes, requests, outputs: report.outputs, metrics: report.metrics, gpu_used: false, rendered_frames: 0 }, null, 2))
})
