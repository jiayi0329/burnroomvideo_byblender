import { Component, Suspense, useEffect, useState, type ReactNode } from 'react'
import { Canvas } from '@react-three/fiber'
import { Bounds, useBounds } from '@react-three/drei/core/Bounds.js'
import { OrbitControls } from '@react-three/drei/core/OrbitControls.js'
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js'
import { MTLLoader } from 'three/examples/jsm/loaders/MTLLoader.js'
import { LoadingManager, type Group, type Mesh, type Material, type Texture } from 'three'
import { recorder } from '@/lib/telemetry/operations'
class SceneBoundary extends Component<
  { children: ReactNode; onFailure: () => void },
  { failed: boolean }
> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch() {
    this.props.onFailure()
  }
  render() {
    return this.state.failed ? (
      <p role="alert">扫描预览解析或WebGL初始化失败，请检查资源后重新加载。</p>
    ) : (
      this.props.children
    )
  }
}

function dispose(object: Group) {
  object.traverse((child) => {
    const mesh = child as Mesh
    mesh.geometry?.dispose()
    for (const material of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]).filter(
      Boolean,
    )) {
      for (const value of Object.values(material))
        if ((value as Texture)?.isTexture) {
          ;(value as Texture).dispose()
        }
      ;(material as Material).dispose()
    }
  })
}
function Scene({ object, reset }: { object: Group; reset: number }) {
  const bounds = useBounds()
  useEffect(() => {
    bounds.refresh(object).clip().fit()
  }, [object, reset, bounds])
  return <primitive object={object} />
}
export default function ScanObjPreview({ objUrl, mtlUrl }: { objUrl: string; mtlUrl: string }) {
  const [object, setObject] = useState<Group>(),
    [error, setError] = useState(false),
    [reset, setReset] = useState(0),
    [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true,
      loaded: Group | undefined
    const manager = new LoadingManager()
    manager.onError = () => {
      if (active) setError(true)
    }
    new MTLLoader(manager)
      .loadAsync(mtlUrl)
      .then((materials) => {
        materials.preload()
        return new OBJLoader(manager).setMaterials(materials).loadAsync(objUrl)
      })
      .then((group) => {
        loaded = group
        if (active) setObject(group)
        else dispose(group)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
      if (loaded) dispose(loaded)
    }
  }, [objUrl, mtlUrl, retry])
  return (
    <section className="panel">
      <p className="scan-preview-title">扫描模型</p>
      <button
        className="ui-button button-outline"
        onClick={() =>
          recorder.record('media_retry', () => {
            setError(false)
            setObject(undefined)
            setRetry((v) => v + 1)
          })
        }
      >
        重新加载扫描预览
      </button>
      {error ? (
        <p role="alert">OBJ、材质、纹理或WebGL加载失败，请查询资产校验结果后重试。</p>
      ) : !object ? (
        <p role="status">正在读取真实OBJ、MTL与纹理…</p>
      ) : (
        <div className="scan-viewport" style={{ height: 420 }}>
          <SceneBoundary key={retry} onFailure={() => setError(true)}>
            <Canvas
              frameloop="demand"
              camera={{ position: [10, 10, 10], fov: 45 }}
              fallback={<p>浏览器不支持WebGL</p>}
            >
              <ambientLight intensity={1.7} />
              <directionalLight position={[6, 12, 8]} intensity={2} />
              <Suspense fallback={null}>
                <Bounds fit clip observe margin={1.2}>
                  <Scene object={object} reset={reset} />
                </Bounds>
              </Suspense>
              <OrbitControls makeDefault />
            </Canvas>
          </SceneBoundary>
        </div>
      )}
      <p className="scan-view-help">鼠标旋转 · 右键平移 · 滚轮缩放</p>
      <button
        className="ui-button button-outline"
        disabled={!object || error}
        onClick={() => recorder.record('view_reset', () => setReset((v) => v + 1))}
      >
        复位扫描模型视角
      </button>
    </section>
  )
}
