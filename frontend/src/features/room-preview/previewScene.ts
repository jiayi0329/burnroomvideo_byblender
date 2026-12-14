import { Material, Mesh, MeshPhysicalMaterial, type Object3D } from 'three'

/** Display-only materials: never mutate the loader cache or dispose its assets. */
export function previewScene(source: Object3D, correctScanTransmission = true) {
  const scene = source.clone(true)
  const materials = new Map<Material, Material>()
  let opaqueCorrections = 0
  function copy(original: Material) {
    let result = materials.get(original)
    if (!result) {
      result = original.clone()
      // Scan GLB exports have transmission=1 despite textured opaque walls.
      // Keep UV, maps, colours, roughness and geometry; only correct refraction
      // on the independent browser preview copy.
      if (
        correctScanTransmission &&
        result instanceof MeshPhysicalMaterial &&
        result.transmission > 0
      ) {
        result.transmission = 0
        opaqueCorrections++
      }
      materials.set(original, result)
    }
    return result
  }
  scene.traverse((object) => {
    if (object instanceof Mesh)
      object.material = Array.isArray(object.material)
        ? object.material.map(copy)
        : copy(object.material)
  })
  return {
    scene,
    opaqueCorrections,
    dispose: () => materials.forEach((material) => material.dispose()),
  }
}
