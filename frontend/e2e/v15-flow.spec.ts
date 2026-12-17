import { test, expect } from '@playwright/test'

// Browser contract fixtures only. These are never used by the application or a real GPU server.
test('V15离线闭环：独立开关、固定确认、任务恢复、真实字段报告及视频失效保护', async ({ page }) => {
  const source = {
    scene_code: 'fixture-v15',
    room_id: 'Room8',
    database_room_id: 91,
    layout_version_id: 12,
    asset_version: 'fixture-asset',
  }
  const id = 'fixture-v15-job',
    media = `/api/room-jobs/${id}/video?scene_code=${source.scene_code}&room_id=Room8`
  let enabled = false,
    posted = false,
    completed = false,
    invalid = false,
    reportOffline = false,
    posts = 0
  const errors: string[] = [], mediaRequests: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  const job = () => ({
    job_id: id,
    scene_code: source.scene_code,
    room_id: 'Room8',
    asset_version: source.asset_version,
    style_preset: 'v15',
    preset: 'story18',
    camera_mode: 'storyboard',
    fps: 24,
    resolution: [1280, 720],
    runtime_state: completed ? 'awaiting_visual_review' : 'rendering',
    completed_frames: completed ? 432 : 17,
    total_frames: 432,
    technical_complete: completed,
    human_acceptance: 'not_recorded',
    video_available: completed,
    video_url: completed ? media : null,
  })
  await page.route('**/local-service/status', (route) =>
    route.fulfill({
      json: {
        configured: true,
        test_submit_enabled: true,
        v15_submit_enabled: enabled,
        spatial_context_enabled: false,
      },
    }),
  )
  await page.route('**/api/**', async (route) => {
    const request = route.request(),
      url = new URL(request.url())
    if (request.method() === 'POST') {
      expect(url.pathname).toBe('/api/room-jobs')
      expect(request.postDataJSON()).toEqual({
        scene_code: source.scene_code,
        room_id: 'Room8',
        asset_version: source.asset_version,
        layout_version_id: 12,
        style_preset: 'v15',
        preset: 'story18',
        camera_mode: 'storyboard',
        baseline_id: 'room8-v15-18s-movie03',
        confirm_render: true,
      })
      expect(request.headers()['idempotency-key']).toMatch(/^[a-z0-9-]{36}$/)
      posts++
      posted = true
      return route.fulfill({
        status: 202,
        headers: { 'X-Request-ID': 'fixture-submit-request' },
        json: job(),
      })
    }
    if (url.pathname.endsWith('/options'))
      return route.fulfill({
        json: {
          render_enabled: true,
          room_ids: ['Room8'],
          style_presets: ['r3', 'v15'],
          camera_modes: ['overview'],
          presets: {
            test: { stage: 'short', duration_seconds: 4, fps: 12, resolution: [960, 540] },
          },
          profiles: {
            v15: {
              enabled: true,
              baseline_id: 'room8-v15-18s-movie03',
              preset: 'story18',
              camera_mode: 'storyboard',
              duration_seconds: 18,
              fps: 24,
              resolution: [1280, 720],
              frame_count: 432,
              cut_seconds: 5,
              private_inputs_configured: true,
              code_available: true,
              custom_parameters_enabled: false,
              requires_confirmation: true,
              requires_idempotency_key: true,
            },
          },
        },
      })
    if (url.pathname.endsWith('/sources')) return route.fulfill({ json: { sources: [source] } })
    if (url.pathname.endsWith('/assets')) return route.fulfill({ json: { assets: [] } })
    if (url.pathname.endsWith('/points')) return route.fulfill({ json: { points: [] } })
    if (url.pathname === '/api/room-jobs')
      return route.fulfill({ json: { jobs: posted ? [job()] : [] } })
    if (url.pathname.endsWith('/report')) {
      if (reportOffline) return route.fulfill({ status: 503, json: { code: 'fixture_offline' } })
      return route.fulfill({
        json: {
          schema_version: 1,
          identity: {
            scene_code: source.scene_code,
            room_id: 'Room8',
            job_id: id,
            asset_version: source.asset_version,
          },
          configuration: {
            configuration_sha256: 'a'.repeat(64),
            baseline_id: 'room8-v15-18s-movie03',
          },
          runtime: {
            state: job().runtime_state,
            phase: completed ? 'result_ready' : 'frame_rendering',
            completed_frames: job().completed_frames,
            total_frames: 432,
            elapsed_seconds: 24,
          },
          technical: {
            status: completed && !invalid ? 'passed' : 'not_completed',
            checks: { video_bytes: invalid ? 'failed' : completed ? 'passed' : 'not_recorded' },
          },
          human_review: { status: 'not_recorded', identity_authenticated: false },
          video: {
            status: invalid ? 'invalid' : completed ? 'verified' : 'pending',
            url: completed && !invalid ? media : null,
          },
          resources: { status: 'not_recorded' },
          failure: null,
          trace: {
            submission: { request_id: 'fixture-original-request' },
            report_request: { request_id: 'fixture-report-request' },
          },
          operations: { available: false, events: [], truncated: false },
        },
      })
    }
    if (url.pathname.endsWith('/video')) {
      mediaRequests.push(url.pathname + url.search)
      return route.fulfill({ status: 503, json: { code: 'no_media_in_offline_fixture' } })
    }
    expect(url.pathname).toBe(`/api/room-jobs/${id}`)
    return route.fulfill({ json: job() })
  })
  await page.goto('/simulation')
  const submit = page.getByRole('button', { name: '确认并提交V15渲染' })
  await expect(submit).toBeDisabled() // R3 permission must not authorize V15.
  await expect(page.getByRole('combobox', { name: '渲染方案' })).toHaveValue('v15')
  enabled = true
  await page.reload()
  await expect(page.getByRole('checkbox')).toBeEnabled()
  await expect(submit).toBeDisabled()
  await page.getByRole('checkbox').check()
  await submit.click()
  await expect(page).toHaveURL(new RegExp(`results\\?scene=${source.scene_code}&job=${id}`))
  await expect(page.getByRole('progressbar')).toHaveAttribute('value', '17')
  await expect(page.getByText('逐帧渲染', { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('progressbar')).toHaveAttribute('value', '17')
  expect(posts).toBe(1)
  completed = true
  await page.getByRole('button', { name: '重新读取任务' }).click()
  await page.getByRole('button', { name: '重新读取报告' }).click()
  await expect(page.getByRole('progressbar')).toHaveAttribute('value', '432')
  await expect(page.getByRole('link', { name: '下载任务运行报告' })).toBeVisible()
  await expect(page.getByText('视频读取失败', { exact: true })).toBeVisible()
  expect(mediaRequests).toContain(media)
  await expect(page.getByRole('link', { name: '下载已有视频' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '重新获取视频' })).toBeVisible()
  await expect(page.getByText('技术完成不等于人工认可', { exact: false })).toBeVisible()
  await page.getByText('分项检查、追踪与阶段记录', { exact: true }).click()
  await expect(page.getByText('原提交 trace_id：', { exact: false })).toContainText(
    'fixture-original-request',
  )
  await expect(page.getByText('本次报告 trace_id：', { exact: false })).toContainText(
    'fixture-report-request',
  )
  await page.setViewportSize({ width: 390, height: 1000 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  )
  await page.screenshot({ path: 'test-results/V15任务报告-390.png', fullPage: true })
  invalid = true
  await page.getByRole('button', { name: '重新读取报告' }).click()
  await expect(page.getByText('视频证据无效，禁止播放下载')).toBeVisible()
  await expect(page.getByRole('link', { name: '下载已有视频' })).toHaveCount(0)
  reportOffline = true
  await page.getByRole('button', { name: '重新读取报告' }).click()
  await expect(page.getByRole('alert').filter({ hasText: '报告刷新已停止' })).toBeVisible()
  expect(posts).toBe(1)
  expect(errors).toEqual([])
})
