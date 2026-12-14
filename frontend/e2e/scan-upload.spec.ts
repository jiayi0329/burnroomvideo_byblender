import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { deflateSync } from 'node:zlib'
// Synthetic ZIP/OBJ/MTL/PNG fixtures, never application fallback assets.
function crc32(data: Buffer) {
  let crc = 0xffffffff
  for (const byte of data) {
    crc ^= byte
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0)
  }
  return (crc ^ 0xffffffff) >>> 0
}
function png() {
  const chunk = (name: string, data: Buffer) => {
    const tag = Buffer.from(name),
      size = Buffer.alloc(4),
      crc = Buffer.alloc(4)
    size.writeUInt32BE(data.length)
    crc.writeUInt32BE(crc32(Buffer.concat([tag, data])))
    return Buffer.concat([size, tag, data, crc])
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(1, 0)
  ihdr.writeUInt32BE(1, 4)
  ihdr[8] = 8
  ihdr[9] = 6
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(Buffer.from([0, 255, 80, 20, 255]))),
    chunk('IEND', Buffer.alloc(0)),
  ])
}
function zip(files: Record<string, Buffer>) {
  const locals: Buffer[] = [],
    central: Buffer[] = []
  let offset = 0
  for (const [name, data] of Object.entries(files)) {
    const filename = Buffer.from(name),
      local = Buffer.alloc(30),
      entry = Buffer.alloc(46),
      crc = crc32(data)
    local.writeUInt32LE(0x04034b50)
    local.writeUInt16LE(20, 4)
    local.writeUInt32LE(crc, 14)
    local.writeUInt32LE(data.length, 18)
    local.writeUInt32LE(data.length, 22)
    local.writeUInt16LE(filename.length, 26)
    entry.writeUInt32LE(0x02014b50)
    entry.writeUInt16LE(20, 4)
    entry.writeUInt16LE(20, 6)
    entry.writeUInt32LE(crc, 16)
    entry.writeUInt32LE(data.length, 20)
    entry.writeUInt32LE(data.length, 24)
    entry.writeUInt16LE(filename.length, 28)
    entry.writeUInt32LE(offset, 42)
    locals.push(local, filename, data)
    central.push(entry, filename)
    offset += local.length + filename.length + data.length
  }
  const directory = Buffer.concat(central),
    end = Buffer.alloc(22)
  end.writeUInt32LE(0x06054b50)
  end.writeUInt16LE(Object.keys(files).length, 8)
  end.writeUInt16LE(Object.keys(files).length, 10)
  end.writeUInt32LE(directory.length, 12)
  end.writeUInt32LE(offset, 16)
  return Buffer.concat([...locals, directory, end])
}
test('扫描ZIP浏览器契约：上传后从自身OBJ、MTL和纹理预览，保持待空间配置', async ({
  page,
}, testInfo) => {
  const files: Record<string, Buffer> = {
    'mesh.obj': Buffer.from(
      'mtllib mesh.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\nusemtl scan\nf 1/1 2/2 3/3\n',
    ),
    'mesh.mtl': Buffer.from('newmtl scan\nKd 1 1 1\nmap_Kd texture.png\n'),
    'texture.png': png(),
    'points.json': Buffer.from('{"points":[{"id":"synthetic-point","position":[0,0,5]}]}'),
  }
  const bytes = zip(files)
  let spatialSaved = false
  const spatial = { version: 'spatial-' + 'a'.repeat(32), triangle_count: 1, outputs: [] }
  let reviewSaved = false
  let buildSubmits = 0
  const build = {
    job_id: 'build-' + 'c'.repeat(32),
    version: spatial.version,
    review_id: 'review-' + 'b'.repeat(32),
    state: 'created',
    phase: 'reserved',
    technical_complete: false,
    outputs: [],
  }
  const built = {
    ...build,
    state: 'awaiting_visual_review',
    phase: 'technical_complete',
    technical_complete: true,
    outputs: [
      { file: 'scene.blend', sha256: 'd'.repeat(64), size_bytes: 20 },
      { file: 'scene.glb', sha256: 'e'.repeat(64), size_bytes: 30 },
    ],
  }
  const review = {
    review_id: 'review-' + 'b'.repeat(32),
    height_m: 2,
    configuration: { floor_z_m: 0, roof_z_m: 2 },
    counts: { interior: 1, boundary: 0, outside: 0 },
    points: [
      {
        id: 'synthetic-point',
        position: [0, 0, 5],
        xy_membership: 'interior',
        within_configured_height: false,
      },
    ],
    ignition: {
      point_id: 'synthetic-point',
      surface_position: [0, 0, 0],
      root_position: [0, 0, 0.03],
    },
  }
  let asset: Record<string, unknown> | undefined,
    textureReads = 0,
    uploads = 0
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.route('**/local-service/status', (r) => r.fulfill({ json: { configured: true } }))
  await page.route('**/api/**', async (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname
    if (path === '/api/model-assets/options')
      return route.fulfill({
        json: {
          upload_enabled: true,
          spatial_api_available: true,
          spatial_context_api_available: true,
          cpu_obj_processing_enabled: true,
          scene_build: {
            api_available: true,
            submission_enabled: true,
            budget: {
              threads: 4,
              timeout_seconds: 600,
              memory_limit_bytes: 8 * 1024 ** 3,
              output_limit_bytes: 2 * 1024 ** 3,
            },
          },
          delete_enabled: true,
          max_zip_bytes: 256 * 1024 ** 2,
          max_glb_bytes: 128 * 1024 ** 2,
        },
      })
    if (path.endsWith('/scene-builds')) {
      if (req.method() === 'POST') {
        buildSubmits++
        expect(req.postDataJSON()).toEqual({
          version: spatial.version,
          review_id: review.review_id,
          confirmed: true,
        })
        return route.fulfill({ status: 202, json: build })
      }
      return route.fulfill({ json: { jobs: buildSubmits ? [built] : [] } })
    }
    if (path.endsWith('/scene-builds/' + build.job_id)) return route.fulfill({ json: built })
    if (path.endsWith('/scene-builds/' + build.job_id + '/report'))
      return route.fulfill({ json: { scope: 'synthetic_browser_contract_only', ...built } })
    if (path.endsWith('/spatial-points'))
      return route.fulfill({ json: { points: [{ id: 'synthetic-point', position: [0, 0, 5] }] } })
    if (path.endsWith('/reviews')) {
      if (req.method() === 'POST') {
        expect(req.postDataJSON()).toMatchObject({
          ignition_point_id: 'synthetic-point',
          floor_z_m: 0,
          roof_z_m: 2,
          height_basis: 'engineering_assumption',
        })
        expect(req.headers()['idempotency-key']).toBeTruthy()
        reviewSaved = true
        return route.fulfill({ status: 201, json: review })
      }
      return route.fulfill({ json: { reviews: reviewSaved ? [review] : [] } })
    }
    if (path.endsWith('/' + review.review_id)) return route.fulfill({ json: review })
    if (path === '/api/model-assets' && req.method() === 'GET')
      return route.fulfill({ json: { assets: asset ? [asset] : [] } })
    if (path === '/api/model-assets' && req.method() === 'POST') {
      const data = req.postDataJSON()
      expect(data.kind).toBe('scan_zip')
      expect(data.sha256).toBe(createHash('sha256').update(bytes).digest('hex'))
      asset = {
        ...data,
        asset_id:
          'asset-' +
          createHash('sha256').update(req.headers()['idempotency-key']).digest('hex').slice(0, 32),
        status: 'awaiting_upload',
        validation: 'not_started',
      }
      return route.fulfill({ status: 201, json: asset })
    }
    if (path.endsWith('/content') && req.method() === 'PUT') {
      uploads++
      expect(req.postDataBuffer()).toEqual(bytes)
      asset = {
        ...asset,
        status: 'awaiting_spatial_configuration',
        validation: 'passed',
        summary: { obj_path: 'mesh.obj', mtl_path: 'mesh.mtl', vertices: 3, faces: 1 },
      }
      return route.fulfill({ json: asset })
    }
    if (path.includes('/files/')) {
      const name = path.split('/files/')[1]
      if (name === 'texture.png') textureReads++
      expect(files[name]).toBeDefined()
      return route.fulfill({
        contentType: name.endsWith('.png') ? 'image/png' : 'text/plain',
        body: files[name],
      })
    }
    if (path.endsWith('/options')) return route.fulfill({ json: { render_enabled: false } })
    if (path.endsWith('/sources')) return route.fulfill({ json: { sources: [] } })
    if (path.endsWith('/spatial-versions')) {
      if (req.method() === 'POST') {
        expect(req.postDataJSON().confirmed).toBe(true)
        expect(req.headers()['idempotency-key']).toBeTruthy()
        spatialSaved = true
        return route.fulfill({ status: 201, json: spatial })
      }
      return route.fulfill({ json: { versions: spatialSaved ? [spatial] : [] } })
    }
    if (path.endsWith('/' + spatial.version)) return route.fulfill({ json: spatial })
    if (asset && path === '/api/model-assets/' + asset.asset_id)
      return route.fulfill({ json: asset })
    throw Error('Unexpected route: ' + path)
  })
  await page.goto('/scenes')
  await expect(page.getByLabel('选择扫描ZIP或GLB')).toBeEnabled()
  await page
    .getByLabel('选择扫描ZIP或GLB')
    .setInputFiles({ name: 'synthetic-scan.zip', mimeType: 'application/zip', buffer: bytes })
  await page.getByRole('button', { name: '上传并校验模型' }).click()
  await expect(page.getByRole('button', { name: '复位扫描模型视角' })).toBeEnabled({
    timeout: 20000,
  })
  await expect(page.getByText('待空间配置', { exact: true })).toBeVisible()
  expect(textureReads).toBeGreaterThan(0)
  expect(uploads).toBe(1)
  await page.getByRole('link', { name: '进入该扫描资产空间配置' }).click()
  await page.getByLabel('新资产边界JSON').fill('[[-0.1,-0.1],[1.1,-0.1],[1.1,1.1],[-0.1,1.1]]')
  await page.getByRole('checkbox', { name: /我已核对该模型以米为单位/ }).check()
  await page.getByRole('button', { name: '保存新空间版本并生成派生OBJ（CPU）' }).click()
  await expect(page.getByText(spatial.version, { exact: true })).toBeVisible()
  const report = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: '下载处理报告' }).click(),
  ])
  expect(report[0].suggestedFilename()).toBe(spatial.version + '-report.json')
  await page.reload()
  await expect(page.getByText(spatial.version, { exact: true })).toBeVisible()
  await expect(page.getByRole('checkbox', { name: /我已核对该模型以米为单位/ })).not.toBeChecked()
  await page.getByRole('button', { name: '读取点位与已保存核验' }).click()
  await page.getByLabel('参考地面Z').fill('0')
  await page.getByLabel('假设屋顶Z').fill('2')
  await page.getByLabel('起火参考扫描点').selectOption('synthetic-point')
  await page.getByRole('checkbox', { name: /我已核对本资产坐标和工程假设/ }).check()
  await page.getByRole('button', { name: '核验并保存空间上下文（CPU）' }).click()
  await expect(page.getByText(review.review_id, { exact: true })).toBeVisible()
  await expect(page.getByText(/候选底座 XYZ 0, 0, 0.03/)).toBeVisible()
  const contextDownload = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: '下载空间核验报告' }).click(),
  ])
  expect(contextDownload[0].suggestedFilename()).toBe(review.review_id + '.json')
  await page.reload()
  await page.getByRole('button', { name: '读取点位与已保存核验' }).click()
  await expect(page.getByText(review.review_id, { exact: true })).toBeVisible()
  await expect(
    page.getByRole('checkbox', { name: /我已核对本资产坐标和工程假设/ }),
  ).not.toBeChecked()
  await page.getByRole('checkbox', { name: /确认仅为此空间版本与核验记录构建独立/ }).check()
  await page.getByRole('button', { name: '确认并提交CPU场景构建' }).click()
  await expect(page.getByText(/CPU构建请求已受理/)).toBeVisible()
  await expect(page.getByRole('button', { name: '确认并提交CPU场景构建' })).toBeDisabled()
  await page.getByRole('button', { name: '查询CPU构建任务' }).click()
  await expect(page.getByRole('link', { name: 'scene.blend', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'scene.glb', exact: true })).toHaveAttribute(
    'href',
    new RegExp('/scene-builds/' + build.job_id + '/files/scene.glb$'),
  )
  const buildReport = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: '下载CPU构建报告' }).click(),
  ])
  expect(buildReport[0].suggestedFilename()).toBe(build.job_id + '-report.json')
  expect(buildSubmits).toBe(1)
  await page.setViewportSize({ width: 390, height: 900 })
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 2),
  ).toBe(true)
  expect(errors).toEqual([])
  await page.screenshot({ path: testInfo.outputPath('synthetic-obj-preview.png'), fullPage: true })
})
