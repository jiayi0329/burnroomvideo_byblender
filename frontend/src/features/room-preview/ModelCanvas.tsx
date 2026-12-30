import { Suspense, useEffect, useMemo } from 'react'
import { Canvas } from '@react-three/fiber'
import { Bounds, useBounds } from '@react-three/drei/core/Bounds.js'
import { OrbitControls } from '@react-three/drei/core/OrbitControls.js'
import { useGLTF } from '@react-three/drei/core/Gltf.js'
import { Box3, Vector3, CanvasTexture } from 'three'
import type { PreviewPoint } from './RoomPreview'
import { previewScene } from './previewScene'

function PointLabel({ id, selected }: { id: string; selected: boolean }) {
  const texture = useMemo(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 128
    canvas.height = 64
    const context = canvas.getContext('2d')!
    context.fillStyle = selected ? '#86632b' : '#17212ddd'
    context.fillRect(0, 0, 128, 64)
    context.fillStyle = '#ffffff'
    context.font = '40px sans-serif'
    context.textAlign = 'center'
    context.fillText(id, 64, 46)
    return new CanvasTexture(canvas)
  }, [id, selected])
  useEffect(() => () => texture.dispose(), [texture])
  return (
    <sprite position={[0, 0.2, 0]} scale={[0.42, 0.21, 1]} renderOrder={2}>
      <spriteMaterial map={texture} depthTest={false} transparent />
    </sprite>
  )
}
function Model({
  url,
  points,
  reset,
  onReady,
  onPointSelect,
  selectedPointId,
  correctScanTransmission = true,
  fitDistanceScale = 1,
}: {
  url: string
  points: PreviewPoint[]
  reset: number
  onReady: (text: string) => void
  onPointSelect?: (id: string) => void
  selectedPointId?: string
  correctScanTransmission?: boolean
  fitDistanceScale?: number
}) {
  const { scene } = useGLTF(url, false, false)
  const preview = useMemo(
    () => previewScene(scene, correctScanTransmission),
    [scene, correctScanTransmission],
  )
  const clone = preview.scene
  useEffect(() => () => preview.dispose(), [preview])
  const bounds = useBounds()
  useEffect(() => {
    bounds.refresh(clone).clip()
    const { center, distance } = bounds.getSize()
    const position = center
      .clone()
      .addScaledVector(
        new Vector3(1, 1, 1).normalize(),
        distance * Math.max(1, Math.min(2, fitDistanceScale)),
      )
    bounds.moveTo(position).lookAt({ target: center })
    const box = new Box3().setFromObject(clone).expandByScalar(0.05)
    onReady(
      `${points.filter((p) => box.containsPoint(new Vector3(...p.position))).length}/${points.length} 个点位在模型包围盒内（非墙面边界核验）${preview.opaqueCorrections ? ' · 网页扫描材质已校正，源资产不变' : ''}`,
    )
  }, [clone, bounds, reset, points, onReady, preview.opaqueCorrections, fitDistanceScale])
  return (
    <>
      <primitive object={clone} />
      {points.map((p) => (
        <mesh
          key={p.id}
          position={p.position}
          onClick={(e) => {
            e.stopPropagation()
            onPointSelect?.(p.id)
          }}
        >
          <sphereGeometry args={[selectedPointId === p.id ? 0.08 : 0.065, 12, 8]} />
          <meshBasicMaterial
            color={p.ignition ? '#ff624d' : selectedPointId === p.id ? '#ffe29c' : p.selectable ? '#ff803d' : '#8ec6ed'}
          />
          <PointLabel id={p.id} selected={selectedPointId === p.id} />
        </mesh>
      ))}
    </>
  )
}
export default function ModelCanvas(props: {
  url: string
  points: PreviewPoint[]
  reset: number
  onReady: (text: string) => void
  onPointSelect?: (id: string) => void
  selectedPointId?: string
  correctScanTransmission?: boolean
  fitDistanceScale?: number
  lightingScale?: number
}) {
  const light = Math.max(0.5, Math.min(3, props.lightingScale ?? 1))
  return (
    <Canvas
      frameloop="demand"
      camera={{ position: [12, 10, 12], fov: 45 }}
      dpr={[1, 1.5]}
      fallback={<p>浏览器不支持 WebGL，请更换支持三维的浏览器。</p>}
    >
      <color attach="background" args={['#141c25']} />
      <ambientLight intensity={1.7 * light} />
      <directionalLight position={[6, 12, 8]} intensity={2 * light} />
      <Suspense fallback={null}>
        <Bounds fit clip observe margin={1.25}>
          <Model {...props} />
        </Bounds>
      </Suspense>
      <OrbitControls makeDefault enableDamping />
    </Canvas>
  )
}
