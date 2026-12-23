import { createApiClient } from '@/lib/api/client'
import { jobs } from '@/features/resources/contracts'
import type { Source } from '@/features/resources/contracts'
import { controlledParameters, type ControlledParameters } from './controlled'
import { controlledPayload, restoreSubmission, submissionSlot, type PendingSubmission } from './submission'

export async function checkWorkbenchParameters(source: Source, parameters: ControlledParameters, signal: AbortSignal) {
  const response = await fetch('/api/room-jobs/controlled-preflight', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...controlledPayload(source, parameters), confirm_render: false }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
  })
  const result = await response.json()
  if (!response.ok || result.scope !== 'configuration_only_not_asset_or_gpu_preflight' || result.creates_task !== false ||
    JSON.stringify(controlledParameters(result.parameter_snapshot?.parameters)) !== JSON.stringify(controlledParameters(parameters)))
    throw Error('参数校验未通过，请稍后重试。')
}

export async function verifyPreviousTask(signal: AbortSignal): Promise<{ raw: string | null; previous?: PendingSubmission }> {
  const raw = localStorage.getItem(submissionSlot)
  if (raw === null) return { raw }
  const previous = restoreSubmission()
  if (!previous?.job_id) throw Error('上次提交结果尚未确认，请先到视频结果页核对。')
  const result = await createApiClient({ enabled: true }).read(`/api/room-jobs/${previous.job_id}?scene_code=${encodeURIComponent(previous.payload.scene_code)}`, { signal })
  const job = jobs({ jobs: [result] })[0]
  if (job.job_id !== previous.job_id || job.scene_code !== previous.payload.scene_code || job.room_id !== 'Room8' ||
    !['awaiting_visual_review', 'failed', 'interrupted'].includes(job.runtime_state))
    throw Error('上个任务仍在运行或状态待核查，暂不能生成新视频。')
  if (localStorage.getItem(submissionSlot) !== raw) throw Error('任务记录已变化，请重新核对。')
  return { raw, previous }
}

export function archivePreviousTask(checked: { raw: string | null; previous?: PendingSubmission }) {
  if (localStorage.getItem(submissionSlot) !== checked.raw) throw Error('任务记录已变化，请重新核对。')
  if (checked.raw && checked.previous?.job_id) {
    // Archive before replacing, never delete the old task or its original key.
    const slot = `${submissionSlot}.completed.${checked.previous.job_id}`
    const existing = localStorage.getItem(slot)
    if (existing && existing !== checked.raw) throw Error('历史任务记录不一致，请保留现场核查。')
    localStorage.setItem(slot, checked.raw)
  }
}
