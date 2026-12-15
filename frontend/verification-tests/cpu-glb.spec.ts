import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { writeFile, readFile, readdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const staticScan = process.env.CPU_STATIC_SCAN === '1'
const expectedSha = staticScan
  ? '3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183'
  : '1fb5f048cec92350be87394b665c025db1039a8a6e70366841abdc8d9650f811'

test('实际CPU产物：纹理、坐标、旋转/平移/缩放、复位和窄屏；不请求生产API', async ({
  page,
}, testInfo) => {
  const errors: string[] = [],
    apiCalls: string[] = [],
    consoleErrors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') consoleErrors.push(m.text() + ' ' + JSON.stringify(m.location()))
  })
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) apiCalls.push(r.url())
  })
  await page.setViewportSize({ width: 1280, height: 1000 })
  await page.goto('/verification/cpu-trial.html')
  const info = page.getByTestId('actual-glb-diagnostics')
  await expect(info).toBeVisible({ timeout: 20000 })
  const actualBytes = await page.request.get('/local-cpu-trial/scene.glb')
  expect(
    createHash('sha256')
      .update(await actualBytes.body())
      .digest('hex'),
  ).toBe(expectedSha)
  const denied = await page.request.post('/local-cpu-trial/manifest')
  expect(denied.status()).toBe(403)
  const deniedTrace = denied.headers()['x-trace-id'],
    readTrace = actualBytes.headers()['x-trace-id']
  await expect
    .poll(async () => {
      const folder = resolve('../data/logs/operations')
      const entries = (
        await Promise.all(
          (await readdir(folder))
            .filter((name) => name.startsWith('cpu-preview-') && name.endsWith('.jsonl'))
            .map((name) => readFile(resolve(folder, name), 'utf8')),
        )
      ).flatMap((text) =>
        text
          .trim()
          .split('\n')
          .map((line) => JSON.parse(line)),
      )
      return [readTrace, deniedTrace].every((trace) =>
        entries.some(
          (entry) =>
            entry.trace_id === trace &&
            entry.operation === 'frontend.asset_read' &&
            entry.duration_ms >= 0 &&
            entry.event === (trace === deniedTrace ? 'failure' : 'success') &&
            !('body' in entry) &&
            !('url' in entry),
        ),
      )
    })
    .toBe(true)
  const parsed = JSON.parse((await info.textContent())!)
  expect(parsed.triangles).toBe(staticScan ? 9204 : 10)
  expect(parsed.textured_materials).toBeGreaterThan(0)
  expect(parsed.source_materials_unchanged).toBe(true)
  if (!staticScan) {
    expect(parsed.bounds_min).toEqual([0, 0, -3])
    expect(parsed.bounds_max).toEqual([4, 2.5, 0])
  } else {
    const vertices = (
      await readFile(resolve('../data/real-src/250e2ed5/original/mesh.obj'), 'utf8')
    )
      .split(/\r?\n/)
      .filter((line) => line.startsWith('v '))
      .map((line) => line.trim().split(/\s+/).slice(1).map(Number))
      .map(([x, y, z]) => [x, z, -y])
    for (let axis = 0; axis < 3; axis++) {
      expect(parsed.bounds_min[axis]).toBeCloseTo(Math.min(...vertices.map((v) => v[axis])), 4)
      expect(parsed.bounds_max[axis]).toBeCloseTo(Math.max(...vertices.map((v) => v[axis])), 4)
    }
  }
  await expect(page.getByText(/0\/0 个点位在模型包围盒内/)).toBeVisible()
  const canvas = page.locator('canvas')
  await expect(canvas).toBeVisible()
  const hash = async () =>
    createHash('sha256')
      .update(await canvas.screenshot())
      .digest('hex')
  await page.waitForTimeout(1600)
  const original = await hash()
  await page.screenshot({ path: testInfo.outputPath('01-actual-glb.png'), fullPage: true })
  const bounds = (await canvas.boundingBox())!,
    x = bounds.x + bounds.width / 2,
    y = bounds.y + bounds.height / 2
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x + 110, y + 35, { steps: 12 })
  await page.mouse.up()
  await page.waitForTimeout(800)
  expect(await hash()).not.toBe(original)
  await page.screenshot({ path: testInfo.outputPath('02-rotated.png'), fullPage: true })
  const rotated = await hash()
  await page.mouse.move(x, y)
  await page.mouse.down({ button: 'right' })
  await page.mouse.move(x + 60, y + 20, { steps: 8 })
  await page.mouse.up({ button: 'right' })
  await page.waitForTimeout(600)
  expect(await hash()).not.toBe(rotated)
  const panned = await hash()
  await page.mouse.wheel(0, -260)
  await page.waitForTimeout(600)
  expect(await hash()).not.toBe(panned)
  await page.getByRole('button', { name: '视角复位', exact: true }).click()
  await page.waitForTimeout(1600)
  await page.screenshot({ path: testInfo.outputPath('03-reset.png'), fullPage: true })
  await page.getByRole('button', { name: '全屏', exact: true }).click()
  await expect.poll(() => page.evaluate(() => Boolean(document.fullscreenElement))).toBe(true)
  await page.evaluate(() => document.exitFullscreen())
  await page.setViewportSize({ width: 390, height: 900 })
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 2))
    .toBe(true)
  await page.screenshot({ path: testInfo.outputPath('04-mobile.png'), fullPage: true })
  expect(apiCalls).toEqual([])
  expect(errors).toEqual([])
  expect(consoleErrors).toEqual([])
  await writeFile(
    testInfo.outputPath('browser-evidence.json'),
    JSON.stringify(
      {
        scope: 'real_preexisting_cpu_glb',
        source_sha256: expectedSha,
        diagnostics: parsed,
        api_calls: apiCalls,
        page_errors: errors,
        console_errors: consoleErrors,
        new_build_started: false,
      },
      null,
      2,
    ),
  )
})
