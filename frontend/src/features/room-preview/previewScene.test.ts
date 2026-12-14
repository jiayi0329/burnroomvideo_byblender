import { expect, it, vi } from 'vitest'
import { BoxGeometry, Group, Mesh, MeshPhysicalMaterial, Texture } from 'three'
import { previewScene } from './previewScene'

it('普通上传GLB保留自身透射材质，不套用Room8扫描修正', () => {
  const source = new Group(),
    material = new MeshPhysicalMaterial({ transmission: 1 })
  source.add(new Mesh(new BoxGeometry(), material))
  const preview = previewScene(source, false)
  expect(((preview.scene.children[0] as Mesh).material as MeshPhysicalMaterial).transmission).toBe(
    1,
  )
  expect(preview.opaqueCorrections).toBe(0)
  preview.dispose()
})

it('修正独立预览副本的扫描透射，保持缓存材质、纹理和几何不变', () => {
  const texture = new Texture()
  const material = new MeshPhysicalMaterial({ map: texture, transmission: 1, roughness: 0.9 })
  const geometry = new BoxGeometry()
  const source = new Group()
  source.add(new Mesh(geometry, material), new Mesh(geometry, [material]))
  const prepared = previewScene(source)
  const copy = (prepared.scene.children[0] as Mesh).material as MeshPhysicalMaterial
  expect(copy).not.toBe(material)
  expect(copy.transmission).toBe(0)
  expect(copy.map).toBe(texture)
  expect(copy.roughness).toBe(material.roughness)
  expect((prepared.scene.children[0] as Mesh).geometry).toBe(geometry)
  expect(((prepared.scene.children[1] as Mesh).material as MeshPhysicalMaterial[])[0]).toBe(copy)
  expect(material.transmission).toBe(1)
  expect((source.children[0] as Mesh).material).toBe(material)
  expect(prepared.opaqueCorrections).toBe(1)
  const copiedDispose = vi.spyOn(copy, 'dispose')
  const originalDispose = vi.spyOn(material, 'dispose')
  const textureDispose = vi.spyOn(texture, 'dispose')
  prepared.dispose()
  expect(copiedDispose).toHaveBeenCalledOnce()
  expect(originalDispose).not.toHaveBeenCalled()
  expect(textureDispose).not.toHaveBeenCalled()
})
