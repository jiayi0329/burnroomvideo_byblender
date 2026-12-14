export const controlledProfile = 'room8-v15-controls-v1'
export interface ControlledParameters {
  smoke_density_scale: number
  exposure_ev: number
}
export const controlledDefaults: ControlledParameters = { smoke_density_scale: 1, exposure_ev: 0 }
export function controlledParameters(value: unknown): ControlledParameters {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('参数格式无效')
  const p = value as Record<string, unknown>
  if (Object.keys(p).sort().join(',') !== 'exposure_ev,smoke_density_scale')
    throw Error('只允许黑烟密度与曝光参数')
  for (const [key, min, max, step] of [
    ['smoke_density_scale', 0.75, 1.25, 0.05],
    ['exposure_ev', -0.5, 0.5, 0.1],
  ] as const) {
    const n = p[key]
    if (
      typeof n !== 'number' ||
      !Number.isFinite(n) ||
      n < min ||
      n > max ||
      Math.abs((n - min) / step - Math.round((n - min) / step)) > 1e-7
    )
      throw Error('参数超出受控范围或步长')
  }
  return { smoke_density_scale: Number(p.smoke_density_scale), exposure_ev: Number(p.exposure_ev) }
}
export function validControlledProfile(value: unknown): boolean {
  if (!value || typeof value !== 'object') return false
  const p = value as Record<string, unknown>,
    schema = p.parameters_schema as Record<string, Record<string, unknown>> | undefined
  return (
    p.profile_id === controlledProfile &&
    p.custom_parameters_enabled === true &&
    p.independent_from_fixed_v15 === true &&
    p.code_available === true &&
    p.baseline_id === 'room8-v15-18s-movie03' &&
    p.preset === 'story18' &&
    p.camera_mode === 'storyboard' &&
    p.duration_seconds === 18 &&
    p.fps === 24 &&
    p.frame_count === 432 &&
    p.cut_seconds === 5 &&
    JSON.stringify(p.resolution) === '[1280,720]' &&
    p.requires_confirmation === true &&
    p.requires_idempotency_key === true &&
    Boolean(schema) &&
    Object.keys(schema!).sort().join(',') === 'exposure_ev,smoke_density_scale' &&
    schema!.smoke_density_scale?.min === 0.75 &&
    schema!.smoke_density_scale?.max === 1.25 &&
    schema!.smoke_density_scale?.step === 0.05 &&
    schema!.smoke_density_scale?.default === 1 &&
    schema!.smoke_density_scale?.unit === 'multiplier' &&
    schema!.exposure_ev?.min === -0.5 &&
    schema!.exposure_ev?.max === 0.5 &&
    schema!.exposure_ev?.step === 0.1 &&
    schema!.exposure_ev?.default === 0 &&
    schema!.exposure_ev?.unit === 'EV'
  )
}
