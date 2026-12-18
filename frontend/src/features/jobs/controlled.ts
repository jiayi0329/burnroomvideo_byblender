export const controlledProfile = 'room8-v15-controls-v2'
export interface ControlledParameters {
  smoke_density_scale: number
  exposure_ev: number
  flame_height_scale?: number
  fire_emission_scale?: number
  spread_duration_s?: number
}
export const controlledDefaults: Required<ControlledParameters> = {
  smoke_density_scale: 1,
  exposure_ev: 0,
  flame_height_scale: 1,
  fire_emission_scale: 1,
  spread_duration_s: 7,
}
export const controlledRules = [
  ['smoke_density_scale', '黑烟密度倍率', 0.75, 1.25, 0.05],
  ['exposure_ev', '曝光补偿 EV', -0.5, 0.5, 0.1],
  ['flame_height_scale', '火舌高度倍率', 0.75, 1.25, 0.05],
  ['fire_emission_scale', '火焰发光倍率', 0.5, 1.5, 0.1],
  ['spread_duration_s', '主要蔓延时长（秒）', 5, 9, 0.5],
] as const
export function controlledParameters(value: unknown): ControlledParameters {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('参数格式无效')
  const p = value as Record<string, unknown>
  if (
    !('smoke_density_scale' in p) ||
    !('exposure_ev' in p) ||
    Object.keys(p).some((k) => !Object.hasOwn(controlledDefaults, k))
  )
    throw Error('只允许已开放的黑烟密度、曝光、火舌高度、火焰发光与蔓延时长参数')
  const result = { ...controlledDefaults }
  for (const [key, , min, max, step] of controlledRules) {
    const n = Object.hasOwn(p, key) ? p[key] : controlledDefaults[key]
    if (
      typeof n !== 'number' ||
      !Number.isFinite(n) ||
      n < min ||
      n > max ||
      Math.abs((n - min) / step - Math.round((n - min) / step)) > 1e-7
    )
      throw Error('参数超出受控范围或步长')
    result[key] = Number(n.toFixed(6))
  }
  return result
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
    Object.keys(schema!).length === 5 &&
    controlledRules.every(
      ([key, , min, max, step]) =>
        schema![key]?.min === min &&
        schema![key]?.max === max &&
        schema![key]?.step === step &&
        schema![key]?.default === controlledDefaults[key],
    ) &&
    schema!.flame_height_scale?.unit === 'multiplier' &&
    schema!.fire_emission_scale?.unit === 'multiplier' &&
    schema!.spread_duration_s?.unit === 'seconds' &&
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
