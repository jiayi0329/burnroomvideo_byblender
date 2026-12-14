import { test, expect } from '@playwright/test'

// Offline browser fixtures: no connection to production and no GPU submission.
test('受控参数：核对不提交，修改撤销确认，旧服务禁用', async ({ page }) => {
  const source = {
    scene_code: 'fixture-controls',
    room_id: 'Room8',
    database_room_id: 91,
    layout_version_id: 12,
    asset_version: 'fixture-asset',
  }
  let checks = 0,
    tasks = 0
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.route('**/local-service/status', (route) =>
    route.fulfill({
      json: {
        configured: true,
        controlled_preflight_enabled: true,
        v15_controlled_submit_enabled: true,
      },
    }),
  )
  await page.route('**/api/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (route.request().method() === 'POST') {
      if (path !== '/api/room-jobs/controlled-preflight') {
        tasks++
        return route.abort()
      }
      checks++
      const body = route.request().postDataJSON()
      expect(body.confirm_render).toBe(false)
      expect(route.request().headers()['idempotency-key']).toBeUndefined()
      return route.fulfill({
        json: {
          scope: 'configuration_only_not_asset_or_gpu_preflight',
          creates_task: false,
          parameter_snapshot: { parameters: body.parameters },
        },
      })
    }
    if (path.endsWith('/sources')) return route.fulfill({ json: { sources: [source] } })
    if (path.endsWith('/options'))
      return route.fulfill({
        json: {
          render_enabled: true,
          camera_modes: ['overview'],
          profiles: {
            v15_controlled: {
              enabled: true,
              private_inputs_configured: true,
              profile_id: 'room8-v15-controls-v2',
              custom_parameters_enabled: true,
              independent_from_fixed_v15: true,
              code_available: true,
              baseline_id: 'room8-v15-18s-movie03',
              preset: 'story18',
              camera_mode: 'storyboard',
              duration_seconds: 18,
              fps: 24,
              frame_count: 432,
              cut_seconds: 5,
              resolution: [1280, 720],
              requires_confirmation: true,
              requires_idempotency_key: true,
              parameters_schema: {
                flame_height_scale: {
                  min: 0.75,
                  max: 1.25,
                  step: 0.05,
                  default: 1,
                  unit: 'multiplier',
                },
                fire_emission_scale: {
                  min: 0.5,
                  max: 1.5,
                  step: 0.1,
                  default: 1,
                  unit: 'multiplier',
                },
                spread_duration_s: { min: 5, max: 9, step: 0.5, default: 7, unit: 'seconds' },
                smoke_density_scale: {
                  min: 0.75,
                  max: 1.25,
                  step: 0.05,
                  default: 1,
                  unit: 'multiplier',
                },
                exposure_ev: { min: -0.5, max: 0.5, step: 0.1, default: 0, unit: 'EV' },
              },
            },
          },
        },
      })
    return route.fulfill({ json: { assets: [], points: [], jobs: [] } })
  })
  await page.goto('/simulation')
  await expect(page.getByText('fixture-controls', { exact: true }).first()).toBeVisible()
  await page.getByRole('combobox', { name: '渲染方案' }).selectOption('v15_controlled')
  const slider = page.getByRole('slider', { name: '黑烟密度倍率' })
  await expect(slider).toBeEnabled()
  for (const name of ['火舌高度倍率', '火焰发光倍率', '主要蔓延时长（秒）'])
    await expect(page.getByRole('slider', { name })).toBeEnabled()
  await expect(page.getByRole('checkbox')).toBeDisabled()
  await page.getByRole('button', { name: '核对实际配置（不渲染）' }).click()
  await expect(page.getByRole('checkbox')).toBeEnabled()
  await page.getByRole('checkbox').check()
  await expect(page.getByRole('button', { name: '确认并提交受控参数V15渲染' })).toBeEnabled()
  await slider.fill('1.2')
  await expect(page.getByRole('checkbox')).not.toBeChecked()
  await expect(page.getByRole('checkbox')).toBeDisabled()
  expect(checks).toBe(1)
  await page.getByRole('slider', { name: '火舌高度倍率' }).fill('1.1')
  await page.getByRole('slider', { name: '火焰发光倍率' }).fill('1.2')
  await page.getByRole('slider', { name: '主要蔓延时长（秒）' }).fill('6')
  await page.getByRole('button', { name: '核对实际配置（不渲染）' }).click()
  await expect(page.getByRole('checkbox')).toBeEnabled()
  await expect(page.getByText(/火舌高度 1.1 倍，火焰发光 1.2 倍，主要蔓延 6 秒/)).toBeVisible()
  expect(checks).toBe(2)
  expect(tasks).toBe(0)
  expect(errors).toEqual([])
  await page.route('**/api/room-jobs/options', (route) =>
    route.fulfill({ json: { render_enabled: true, profiles: {} } }),
  )
  await page.reload()
  await expect(page.getByText('fixture-controls', { exact: true }).first()).toBeVisible()
  await page.getByRole('combobox', { name: '渲染方案' }).selectOption('v15_controlled')
  await expect(page.getByRole('slider', { name: '黑烟密度倍率' })).toBeDisabled()
  await expect(page.getByText('受控参数接口待部署；不会提交或模拟渲染结果。')).toBeVisible()
  expect(tasks).toBe(0)
})
