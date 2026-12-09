export const baselineId = 'room8-v15-18s-movie03'
// Fail closed if the server changes any part of the approved fixed profile.
export function validV15Profile(value: unknown): boolean {
  if (!value || typeof value !== 'object') return false
  const p = value as Record<string, unknown>
  return (
    p.enabled === true &&
    p.baseline_id === baselineId &&
    p.preset === 'story18' &&
    p.camera_mode === 'storyboard' &&
    p.duration_seconds === 18 &&
    p.fps === 24 &&
    p.frame_count === 432 &&
    p.cut_seconds === 5 &&
    JSON.stringify(p.resolution) === '[1280,720]' &&
    p.private_inputs_configured === true &&
    p.code_available === true &&
    p.custom_parameters_enabled === false &&
    p.requires_confirmation === true &&
    p.requires_idempotency_key === true
  )
}
