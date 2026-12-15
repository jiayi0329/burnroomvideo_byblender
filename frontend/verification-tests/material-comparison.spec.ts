import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { writeFile } from 'node:fs/promises'

test('真实扫描同机位材质单因素对照，不改原GLB', async ({ page }, info) => {
  test.skip(process.env.CPU_STATIC_SCAN !== '1', '仅针对已核验的真实扫描产物')
  const errors: string[] = [],
    api: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) api.push(r.url())
  })
  await page.setViewportSize({ width: 1280, height: 1000 })
  const results: object[] = []
  for (const mode of ['raw', 'opaque', 'light']) {
    await page.goto(`/verification/cpu-trial.html?material=${mode}`)
    const diagnostics = page.getByTestId('actual-glb-diagnostics')
    await expect(diagnostics).toBeVisible()
    await expect(page.getByText(/0\/0 个点位在模型包围盒内/)).toBeVisible()
    await page.waitForTimeout(1800)
    const response = await page.request.get('/local-cpu-trial/scene.glb')
    const sha = createHash('sha256')
      .update(await response.body())
      .digest('hex')
    expect(sha).toBe('3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183')
    const parsed = JSON.parse((await diagnostics.textContent())!)
    expect(parsed.source_materials[0].transmission).toBe(1)
    expect(parsed.triangles).toBe(9204)
    if (mode === 'opaque')
      await expect(page.getByText(/网页扫描材质已校正，源资产不变/)).toBeVisible()
    await page.screenshot({ path: info.outputPath(`${mode}.png`), fullPage: true })
    results.push({
      mode,
      source_sha256: sha,
      diagnostics: parsed,
      trace_id: response.headers()['x-trace-id'],
    })
  }
  expect(errors).toEqual([])
  expect(api).toEqual([])
  await writeFile(
    info.outputPath('comparison.json'),
    JSON.stringify({ results, errors, api, visual_approved: false }, null, 2),
  )
})
