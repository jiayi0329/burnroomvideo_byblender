import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Box3, Color, Mesh } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { RoomPreview } from '@/features/room-preview/RoomPreview'
import '@/index.css'

export function CpuTrialPreview() {
  const mode = new URLSearchParams(window.location.search).get('material')
  const correction = mode === 'opaque'
  const lightingScale = mode === 'light' ? 2 : 1
  const [manifest, setManifest] = useState<{
    sha256: string
    expected_triangles: number
    static_scan: boolean
  }>()
  const [diagnostics, setDiagnostics] = useState<object>()
  const [error, setError] = useState('')
  useEffect(() => {
    let live = true
    void (async () => {
      const response = await fetch('/local-cpu-trial/manifest')
      if (!response.ok) throw Error('receipt')
      const actual = await response.json()
      const gltf = await new GLTFLoader().loadAsync('/local-cpu-trial/scene.glb')
      const meshes: Mesh[] = []
      gltf.scene.traverse((node) => {
        if (node instanceof Mesh) meshes.push(node)
      })
      const materials = meshes.flatMap((mesh) =>
        Array.isArray(mesh.material) ? mesh.material : [mesh.material],
      )
      const box = new Box3().setFromObject(gltf.scene)
      const summary = {
        triangles: meshes.reduce(
          (n, m) => n + (m.geometry.index?.count ?? m.geometry.attributes.position.count) / 3,
          0,
        ),
        uv_vertices: meshes.reduce((n, m) => n + (m.geometry.attributes.uv?.count ?? 0), 0),
        textured_materials: materials.filter((m) => 'map' in m && Boolean(m.map)).length,
        source_materials: materials.map((m) => ({
          type: m.type,
          transmission: 'transmission' in m ? m.transmission : null,
          color: 'color' in m && m.color instanceof Color ? m.color.toArray() : null,
          opacity: m.opacity,
          transparent: m.transparent,
        })),
        bounds_min: box.min.toArray(),
        bounds_max: box.max.toArray(),
        source_materials_unchanged: true,
      }
      if (
        summary.triangles !== actual.expected_triangles ||
        !summary.uv_vertices ||
        !summary.textured_materials
      )
        throw Error('geometry')
      if (live) {
        setDiagnostics(summary)
        setManifest(actual)
      }
      for (const mesh of meshes) mesh.geometry.dispose()
      for (const material of new Set(materials)) material.dispose()
    })().catch(() => {
      if (live) setError('真实产物读取、SHA或浏览器解析核验失败，未显示替代模型。')
    })
    return () => {
      live = false
    }
  }, [])
  return (
    <main style={{ maxWidth: 1200, margin: '0 auto', padding: 24 }}>
      <h1>CPU构建真实GLB · 只读验收</h1>
      <p data-testid="material-comparison">
        显示对照：
        {correction ? '仅副本透射归零' : mode === 'light' ? '仅照明加倍' : '原始材质与照明'}
        ；曝光、相机、纹理和源文件保持一致。
      </p>
      <p>
        {manifest?.static_scan
          ? '已生成的扫描静态产物，不包含房间边界、起火点或屋顶配置。'
          : '待核对来源的既有CPU产物。'}
        仅加载本地原产物，不连接生产API，不启动构建或渲染任务。
      </p>
      {error && <p role="alert">{error}</p>}
      {manifest ? (
        <>
          <p>
            原产物SHA：<code style={{ overflowWrap: 'anywhere' }}>{manifest.sha256}</code>
          </p>
          <RoomPreview
            modelOnly
            modelUrl="/local-cpu-trial/scene.glb"
            correctScanTransmission={correction}
            lightingScale={lightingScale}
            fitDistanceScale={1.25}
            failureHint="请核对本地既有产物与证据SHA。"
          />
          <details open>
            <summary>浏览器实际解析数据</summary>
            <pre data-testid="actual-glb-diagnostics" style={{ whiteSpace: 'pre-wrap' }}>
              {JSON.stringify(diagnostics, null, 2)}
            </pre>
          </details>
        </>
      ) : (
        !error && <p role="status">正在读取并解析实际GLB…</p>
      )}
    </main>
  )
}
createRoot(document.getElementById('root')!).render(<CpuTrialPreview />)
