import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'

// Tiny synthetic GLB exercises real Three.js decoding. Not a private scan,
// production API response or evidence of Blender/GPU rendering.
function glb() {
  const binary = Buffer.alloc(36)
  ;[0, 0, 0, 1, 0, 0, 0, 1, 0].forEach((v, i) => binary.writeFloatLE(v, i * 4))
  const data = {
    asset: { version: '2.0' },
    buffers: [{ byteLength: 36 }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 36 }],
    accessors: [
      {
        bufferView: 0,
        componentType: 5126,
        count: 3,
        type: 'VEC3',
        min: [0, 0, 0],
        max: [1, 1, 0],
      },
    ],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
    nodes: [{ mesh: 0 }],
    scenes: [{ nodes: [0] }],
    scene: 0,
  }
  const raw = Buffer.from(JSON.stringify(data)),
    json = Buffer.concat([raw, Buffer.alloc((4 - (raw.length % 4)) % 4, 32)])
  const result = Buffer.alloc(12 + 8 + json.length + 8 + binary.length)
  result.write('glTF')
  result.writeUInt32LE(2, 4)
  result.writeUInt32LE(result.length, 8)
  result.writeUInt32LE(json.length, 12)
  result.writeUInt32LE(0x4e4f534a, 16)
  json.copy(result, 20)
  result.writeUInt32LE(binary.length, 20 + json.length)
  result.writeUInt32LE(0x004e4942, 24 + json.length)
  binary.copy(result, 28 + json.length)
  return result
}
test('上传资产离线浏览器契约：GLB真实解码、同一ID、下载及确认删除，无裁切或渲染', async ({
  page,
}, testInfo) => {
  const bytes = glb(),
    sha = createHash('sha256').update(bytes).digest('hex')
  let asset: Record<string, unknown> | undefined,
    posts = 0,
    puts = 0,
    deletes = 0,
    contentReads = 0,
    getReads = 0
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.route('**/local-service/status', (route) =>
    route.fulfill({ json: { configured: true } }),
  )
  await page.route('**/api/**', async (route) => {
    const request = route.request(),
      path = new URL(request.url()).pathname
    if (path === '/api/model-assets/options')
      return route.fulfill({
        json: {
          upload_enabled: true,
          delete_enabled: true,
          max_zip_bytes: 256 * 1024 ** 2,
          max_glb_bytes: 128 * 1024 ** 2,
        },
      })
    if (path === '/api/model-assets' && request.method() === 'GET')
      return route.fulfill({ json: { assets: asset && asset.status !== 'deleted' ? [asset] : [] } })
    if (path === '/api/model-assets' && request.method() === 'POST') {
      posts++
      const payload = request.postDataJSON()
      expect(payload.sha256).toBe(sha)
      expect(payload.kind).toBe('preview_glb')
      const id =
        'asset-' +
        createHash('sha256').update(request.headers()['idempotency-key']).digest('hex').slice(0, 32)
      asset = { ...payload, asset_id: id, status: 'awaiting_upload', validation: 'not_started' }
      return route.fulfill({ status: 201, json: asset })
    }
    if (path.endsWith('/content') && request.method() === 'PUT') {
      puts++
      expect(request.postDataBuffer()).toEqual(bytes)
      asset = { ...asset, status: 'preview_only', validation: 'passed' }
      return route.fulfill({ json: asset })
    }
    if (path.endsWith('/content')) {
      contentReads++
      if (request.method() === 'GET') getReads++
      return route.fulfill({
        headers: {
          'Content-Type': 'model/gltf-binary',
          'Content-Length': String(bytes.length),
          'X-Asset-SHA256': sha,
        },
        body: request.method() === 'HEAD' ? Buffer.alloc(0) : bytes,
      })
    }
    if (request.method() === 'DELETE') {
      deletes++
      expect(request.postDataJSON()).toEqual({ confirm_delete: true })
      asset = { ...asset, status: 'deleted' }
      return route.fulfill({ json: asset })
    }
    if (path.endsWith('/options')) return route.fulfill({ json: { render_enabled: false } })
    if (path.endsWith('/sources')) return route.fulfill({ json: { sources: [] } })
    throw Error('Unexpected API route: ' + path)
  })
  await page.goto('/scenes')
  await expect(page.getByLabel('选择扫描ZIP或GLB')).toBeEnabled()
  await page
    .getByLabel('选择扫描ZIP或GLB')
    .setInputFiles({ name: 'synthetic-triangle.glb', mimeType: 'model/gltf-binary', buffer: bytes })
  await page.getByRole('button', { name: '上传并校验模型' }).click()
  await expect(page.getByRole('button', { name: /synthetic-triangle.glb/ })).toBeVisible()
  await expect(page.getByText('0/0 个点位在模型包围盒内（非墙面边界核验）')).toBeVisible({
    timeout: 20000,
  })
  expect(contentReads).toBeGreaterThan(0)
  const beforeRetry = getReads
  await page.locator('#model-import').getByRole('button', { name: '重新获取', exact: true }).click()
  await expect.poll(() => getReads).toBeGreaterThan(beforeRetry)
  await expect(page.getByText('GLB资产 · 仅供预览')).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('synthetic-glb-preview.png'), fullPage: true })
  const download = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: '下载上传原文件' }).click(),
  ])
  expect(download[0].suggestedFilename()).toBe('synthetic-triangle.glb')
  await expect(page.getByRole('button', { name: '移除上传资产' })).toBeDisabled()
  await page.getByRole('checkbox', { name: /确认移除该上传资产登记/ }).check()
  await page.getByRole('button', { name: '移除上传资产' }).click()
  await expect(page.getByRole('button', { name: /synthetic-triangle.glb/ })).toHaveCount(0)
  expect(posts).toBe(1)
  expect(puts).toBe(1)
  expect(deletes).toBe(1)
  expect(errors).toEqual([])
})
