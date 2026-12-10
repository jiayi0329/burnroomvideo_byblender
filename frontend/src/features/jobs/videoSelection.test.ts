import { expect, it } from 'vitest'
import { preferredVideoJob, videoVersionLabel } from './videoSelection'
import type { Job } from '@/features/resources/contracts'
const old: Job = {
  job_id: 'old',
  preset: 'final',
  style_preset: 'r3',
  runtime_state: 'awaiting_visual_review',
  technical_complete: true,
  video_available: true,
  video_url: '/api/room-jobs/old/video?scene_code=s',
  asset_version: 'a',
}
const current: Job = { ...old, job_id: 'new', style_preset: 'v15', preset: 'story18' }
it('真实完成的同版本V15优先，不能继续固定选V1', () => {
  expect(preferredVideoJob([old, current], 'a')).toBe(current)
  expect(videoVersionLabel(current)).toContain('V15')
})
it('未完成、无视频或其他资产版本的V15不能冒充已生成成果', () => {
  for (const change of [
    { technical_complete: false },
    { video_available: false },
    { video_url: null },
    { asset_version: 'b' },
  ])
    expect(preferredVideoJob([old, { ...current, ...change }], 'a')).toBe(old)
  expect(videoVersionLabel(old)).toContain('历史对照')
  expect(preferredVideoJob([])).toBeUndefined()
})
