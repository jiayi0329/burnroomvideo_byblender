import { useGLTF } from '@react-three/drei/core/Gltf.js'
/** Explicit user retry; remove only this URL from the loader cache. */
export function clearModelCache(url: string) {
  useGLTF.clear(url)
}
