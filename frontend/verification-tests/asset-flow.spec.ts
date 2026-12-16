import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, writeFile, readdir } from 'node:fs/promises'
import { resolve } from 'node:path'

test('本地真实API：选择扫描、查询既有构建、预览、报告和BLEND/GLB下载', async ({ page }, info) => {
  test.setTimeout(60000)
  const receipt = JSON.parse(
    await readFile(resolve('../data/cpu/d1c222a5/download-receipt.json'), 'utf8'),
  )
  const assetRoot = resolve(receipt.glb, '../../../..')
  const before = createHash('sha256')
    .update(await readFile(resolve(assetRoot, 'record.json')))
    .digest('hex')
  const errors: string[] = [],
    writes: string[] = [],
    requests: object[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  page.on('request', (r) => {
    if (!['GET', 'HEAD'].includes(r.method())) writes.push(r.method())
  })
  page.on('response', (r) => {
    if (r.url().includes('/api/model-assets'))
      requests.push({
        path: new URL(r.url()).pathname,
        status: r.status(),
        trace_id: r.headers()['x-trace-id'],
        request_id: r.headers()['x-request-id'],
      })
  })
  await page.setViewportSize({ width: 1280, height: 1000 })
  await page.goto('/verification/asset-flow.html')
  await page.getByRole('button', { name: /room8-source-copy.zip/ }).click()
  await page.getByRole('link', { name: '进入该扫描资产空间配置' }).click()
  await page.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(
    page.getByText('技术校验通过；人工视觉审核未记录，新资产仍不可提交火灾渲染。'),
  ).toBeVisible()
  await page.getByRole('button', { name: '查看派生GLB预览' }).click()
  await expect(page.getByText(/网页扫描材质已校正，源资产不变/)).toBeVisible({ timeout: 20000 })
  await page.waitForTimeout(1600)
  await page.screenshot({ path: info.outputPath('asset-preview.png'), fullPage: true })
  const downloads = []
  for (const name of ['下载CPU构建报告', 'scene.blend', 'scene.glb']) {
    const waiting = page.waitForEvent('download')
    await page.getByRole('link', { name, exact: true }).click()
    const download = await waiting
    const path = info.outputPath(name === '下载CPU构建报告' ? 'downloaded-report.json' : name)
    await download.saveAs(path)
    const bytes = await readFile(path)
    const sha = createHash('sha256').update(bytes).digest('hex')
    if (name === '下载CPU构建报告')
      expect(JSON.parse(bytes.toString()).outputs).toEqual(receipt.outputs)
    else expect(sha).toBe(receipt.outputs.find((p: { file: string }) => p.file === name).sha256)
    downloads.push({ name, sha256: sha, bytes: bytes.length })
  }
  await page.reload()
  await page.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(page.getByRole('link', { name: 'scene.glb', exact: true })).toBeVisible()
  expect(
    createHash('sha256')
      .update(await readFile(resolve(assetRoot, 'record.json')))
      .digest('hex'),
  ).toBe(before)
  expect(writes).toEqual([])
  expect(errors).toEqual([])
  await expect
    .poll(async () => {
      const folder = resolve('../data/logs/operations')
      const logs = (
        await Promise.all(
          (await readdir(folder))
            .filter((n) => n.endsWith('.jsonl'))
            .map((n) => readFile(resolve(folder, n), 'utf8')),
        )
      ).flatMap((t) =>
        t
          .trim()
          .split('\n')
          .filter(Boolean)
          .map((l) => JSON.parse(l)),
      )
      return requests.every((item) => {
        const request = item as { request_id?: string }
        return (
          Boolean(request.request_id) &&
          logs.some(
            (e) =>
              e.request_id === request.request_id &&
              e.operation === 'http.request' &&
              e.event === 'success' &&
              e.duration_ms >= 0,
          )
        )
      })
    })
    .toBe(true)
  await writeFile(
    info.outputPath('evidence.json'),
    JSON.stringify(
      {
        scope: 'local_real_api_existing_artifacts',
        downloads,
        requests,
        errors,
        writes,
        new_build_started: false,
        production_verified: false,
      },
      null,
      2,
    ),
  )
})
