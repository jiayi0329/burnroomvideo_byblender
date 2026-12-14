import type { Job } from '@/features/resources/contracts'
export function preferredVideoJob(jobs: Job[], assetVersion?: string): Job | undefined {
  const completed = jobs.filter(
    (j) =>
      j.technical_complete === true &&
      j.video_available === true &&
      Boolean(j.video_url) &&
      (!assetVersion || j.asset_version === assetVersion),
  )
  return (
    [...completed.filter((j) => j.style_preset === 'v15' && j.preset === 'story18')].sort((a, b) =>
      b.job_id.localeCompare(a.job_id),
    )[0] ??
    completed
      .filter((j) => j.preset === 'final')
      .sort((a, b) => b.job_id.localeCompare(a.job_id))[0]
  )
}
export function videoVersionLabel(job?: Job) {
  return !job
    ? '尚无可用成果'
    : job.style_preset === 'v15_controlled'
      ? 'V15 · 受控参数实验成果'
      : job.style_preset === 'v15'
        ? 'V15 · 新任务成果'
        : 'V1/R3 · 历史对照'
}
