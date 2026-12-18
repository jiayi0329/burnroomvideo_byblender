import { describe, expect, it } from 'vitest'
import { controlledDefaults, controlledParameters, validControlledProfile } from './controlled'
import { controlledPayload } from './submission'

describe('受控参数边界', () => {
  it('兼容原两参数输入，并将五项实际值完整传入任务正文', () => {
    expect(controlledParameters({ smoke_density_scale: 1, exposure_ev: 0 })).toEqual(controlledDefaults)
    const parameters = { smoke_density_scale: 1.25, exposure_ev: -0.5,
      flame_height_scale: 1.2, fire_emission_scale: 1.5, spread_duration_s: 5 }
    const payload = controlledPayload(
      { scene_code: 'test', room_id: 'Room8', asset_version: 'version', layout_version_id: 1 },
      parameters,
    )
    expect(payload.parameters).toEqual(parameters)
    expect(controlledDefaults.spread_duration_s).toBe(7)
    expect(() => controlledParameters({ ...parameters, unknown: 1 })).toThrow('火舌高度')
  })
  it('默认值保持固定视觉参数，拒绝未知字段和非有限数', () => {
    expect(controlledParameters(controlledDefaults)).toEqual(controlledDefaults)
    for (const p of [
      { ...controlledDefaults, extra: 1 },
      { ...controlledDefaults, exposure_ev: NaN },
      { ...controlledDefaults, smoke_density_scale: 1.01 },
      { ...controlledDefaults, exposure_ev: 0.6 },
      { ...controlledDefaults, flame_height_scale: 1.3 },
      { ...controlledDefaults, fire_emission_scale: 0.55 },
      { ...controlledDefaults, spread_duration_s: 9.5 },
    ]) {
      expect(() => controlledParameters(p)).toThrow()
    }
  })
  it('缺失真实后端能力时不能启用', () => {
    expect(validControlledProfile(undefined)).toBe(false)
    expect(validControlledProfile({ enabled: true })).toBe(false)
  })
  it('参数进入独立提交正文，保留18秒固定分镜', () => {
    const p = controlledPayload(
      { scene_code: 'test', room_id: 'Room8', asset_version: 'version', layout_version_id: 1 },
      { smoke_density_scale: 1.2, exposure_ev: 0.2 },
    )
    expect(p.style_preset).toBe('v15_controlled')
    expect(p.preset).toBe('story18')
    expect(p.camera_mode).toBe('storyboard')
    expect(p.parameters.smoke_density_scale).toBe(1.2)
  })
})
