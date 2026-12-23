import { test, expect } from '@playwright/test'
import { controlledDefaults, controlledRules, controlledProfile } from '../src/features/jobs/controlled'

test('五项参数从工作台确认到原样提交；这里只提交接口替身', async ({ page }) => {
  const source = { scene_code: 'TEST', room_id: 'Room8', database_room_id: 1, layout_version_id: 1, asset_version: 'asset-v1' }
  const posts: { path: string; body: Record<string, unknown> }[] = []
  const keys: string[] = []
  let submitted = 0, previousRunning = false
  const schema = Object.fromEntries(controlledRules.map(([key, , min, max, step]) => [key, { min, max, step, default: controlledDefaults[key], unit: key === 'spread_duration_s' ? 'seconds' : key === 'exposure_ev' ? 'EV' : 'multiplier' }]))
  const profile = { profile_id: controlledProfile, custom_parameters_enabled: true, independent_from_fixed_v15: true,
    code_available: true, baseline_id: 'room8-v15-18s-movie03', preset: 'story18', camera_mode: 'storyboard',
    duration_seconds: 18, fps: 24, frame_count: 432, cut_seconds: 5, resolution: [1280, 720], requires_confirmation: true,
    requires_idempotency_key: true, parameters_schema: schema, enabled: true, private_inputs_configured: true }
  await page.route('**/local-service/status', route => route.fulfill({ json: { configured: true, spatial_context_enabled: true, controlled_preflight_enabled: true, v15_controlled_submit_enabled: true } }))
  await page.route('**/room-assets/**', route => route.fulfill({ status: 200, contentType: 'model/gltf-binary', body: '' }))
  await page.route('**/api/**', route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (request.method() === 'POST') {
      const body = request.postDataJSON(); posts.push({ path, body })
      if (path === '/api/room-jobs/controlled-preflight') return route.fulfill({ json: { scope: 'configuration_only_not_asset_or_gpu_preflight', creates_task: false, parameter_snapshot: { parameters: body.parameters } } })
      if (path === '/api/room-jobs') {
        submitted++; keys.push(request.headers()['idempotency-key'])
        return route.fulfill({ status: 202, json: { job_id: `controlled-fixture-${submitted}`, scene_code: 'TEST', room_id: 'Room8' } })
      }
      return route.fulfill({ status: 403, json: {} })
    }
    if (/\/controlled-fixture-\d+$/.test(path)) return route.fulfill({ json: { job_id: path.split('/').at(-1), scene_code: 'TEST', room_id: 'Room8', runtime_state: previousRunning ? 'rendering' : 'awaiting_visual_review' } })
    return route.fulfill({ json: path.endsWith('/options') ? { render_enabled: true, room_ids: ['Room8'], profiles: { v15_controlled: profile } }
      : path.endsWith('/sources') ? { sources: [source] }
        : path.endsWith('/assets') ? { assets: [{ id: 1, kind: 'room_glb', uploaded: true, size_bytes: 100, sha256: 'a'.repeat(64) }] }
          : path.endsWith('/points') ? { points: [{ device: 22, x: 1, y: 1, z: 0, review_kind: null }] }
            : path.endsWith('/spatial-context') ? { ...source, file_job_id: 'spatial-fixture', verified: true, verification_scope: 'file_consistency_only', source: { glb_sha256: 'a'.repeat(64) }, boundary: { polygon_raw_xy: [[0,0],[2,0],[2,2],[0,2]], floor_z: -1.35 }, members: { interior: [22], boundary: [] }, ignition: { device: 22, position_raw_xyz: [1,1,0] } }
              : { jobs: [{ ...source, job_id: 'spatial-fixture', preset: 'final', runtime_state: 'awaiting_visual_review', technical_complete: true }], has_more: false } })
  })
  await page.goto('/workbench')
  await page.getByRole('button', { name: '一键检测', exact: true }).click()
  await expect(page.getByLabel('房间边界', { exact: true })).toHaveValue('4个顶点（已有配置）')
  await page.getByLabel('确认使用当前已登记房间').check()
  await page.getByRole('button', { name: '下一步' }).click()
  await page.getByLabel('渲染方案').selectOption('v15_controlled')
  await page.getByRole('spinbutton', { name: '火焰亮度数值' }).fill('0.55')
  await expect(page.getByRole('button', { name: '确认参数并继续' })).toBeDisabled()
  await page.getByRole('spinbutton', { name: '火焰亮度数值' }).fill('1.2')
  await page.getByRole('spinbutton', { name: '火舌高度数值' }).fill('1.25')
  await page.getByRole('spinbutton', { name: '黑烟密度数值' }).fill('1.1')
  await page.getByRole('spinbutton', { name: '主要蔓延时长数值' }).fill('8')
  await page.getByRole('spinbutton', { name: '画面曝光数值' }).fill('0.2')
  await page.getByRole('button', { name: '确认参数并继续' }).click()
  await expect(page.getByRole('button', { name: '核对实际配置（不渲染）' })).toHaveCount(0)
  await expect(page.getByText('受控渲染配置', { exact: true })).toHaveCount(0)
  await page.screenshot({ path: 'test-results/workbench-generate.png', fullPage: true })
  await page.getByRole('button', { name: '生成视频', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '确认生成视频' })).toBeVisible()
  await page.getByRole('button', { name: '确认生成', exact: true }).click()
  await expect(page).toHaveURL(/results\?scene=TEST&job=controlled-fixture-1/)
  expect(posts.map(p => p.path)).toEqual(['/api/room-jobs/controlled-preflight', '/api/room-jobs'])
  const values = { smoke_density_scale: 1.1, exposure_ev: 0.2, flame_height_scale: 1.25, fire_emission_scale: 1.2, spread_duration_s: 8 }
  expect(posts[0].body.parameters).toEqual(values)
  expect(posts[0].body.confirm_render).toBe(false)
  expect(posts[1].body.parameters).toEqual(values)
  expect(posts[1].body.style_preset).toBe('v15_controlled')
  // A fresh workbench can create a second task only after querying the old terminal state.
  await page.goto('/workbench')
  await page.getByRole('button', { name: '一键检测', exact: true }).click()
  await expect(page.getByLabel('房间边界', { exact: true })).toHaveValue('4个顶点（已有配置）')
  await page.getByLabel('确认使用当前已登记房间').check()
  await page.getByRole('button', { name: '下一步' }).click()
  await page.getByLabel('渲染方案').selectOption('v15_controlled')
  await page.getByRole('spinbutton', { name: '黑烟密度数值' }).fill('1.2')
  await page.getByRole('button', { name: '确认参数并继续' }).click()
  previousRunning = true
  await page.getByRole('button', { name: '生成视频', exact: true }).click()
  await expect(page.getByText('上个任务仍在运行或状态待核查，暂不能生成新视频。')).toBeVisible()
  expect(submitted).toBe(1)
  previousRunning = false
  await page.getByRole('button', { name: '生成视频', exact: true }).click()
  await page.getByRole('button', { name: '确认生成', exact: true }).click()
  await expect(page).toHaveURL(/results\?scene=TEST&job=controlled-fixture-2/)
  expect(submitted).toBe(2); expect(keys[0]).not.toBe(keys[1])
  expect(await page.evaluate(() => localStorage.getItem('burnscape.test-submission.v1.completed.controlled-fixture-1'))).not.toBeNull()
})


