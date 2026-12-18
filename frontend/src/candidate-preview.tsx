// Development-only candidate view. Not referenced by the production application entry.
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import ScanObjPreview from '@/features/resources/ScanObjPreview'
import './index.css'

type Metadata = { scene_code: string; vertices: number; faces: number; point_count: number }
export function CandidatePreview() {
  const [data, setData] = useState<Metadata>(), [error, setError] = useState(false)
  useEffect(() => {
    let live = true
    void fetch('/__candidate/metadata', { signal: AbortSignal.timeout(10000) }).then(async response => {
      if (!response.ok) throw Error('Local bridge unavailable')
      const value = await response.json()
      if (live) setData(value)
    }).catch(() => { if (live) setError(true) })
    return () => { live = false }
  }, [])
  return <main style={{ maxWidth: 1100, margin: '24px auto', padding: 20 }}>
    <h1>本地候选模型核对</h1>
    <p>只读预览已下载的真实文件；没有登记生产资产，不是正式云端导入成功页面。</p>
    {error && <p role="alert">本地候选文件桥接未启动。此页面不能独立查询生产数据。</p>}
    {data && <>
      <h2>{data.scene_code}</h2>
      <p>源模型：{data.vertices}个顶点、{data.faces}个面；扫描点位：{data.point_count}个。</p>
      <p>保留原OBJ、UV、材质和纹理。坐标单位、空间边界、地面落点与渲染适用性仍待核验。</p>
      <ScanObjPreview objUrl="/__candidate/source/mesh.obj" mtlUrl="/__candidate/source/mesh.mtl" />
      <p>鼠标旋转、滚轮缩放、右键平移。先确认真实三维内容与全景照片是否符合预期。</p>
    </>}
  </main>
}
createRoot(document.getElementById('root')!).render(<CandidatePreview />)
