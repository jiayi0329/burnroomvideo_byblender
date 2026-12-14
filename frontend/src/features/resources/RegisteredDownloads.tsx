import { useRef, useState } from 'react'
import { useResources } from './context'
import { Button } from '@/components/ui/button'
export function RegisteredDownloads() {
  const r = useResources(),
    lock = useRef(false)
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState('')
  async function download(id: number, kind: string, expected: string) {
    if (lock.current || r.status !== 'connected' || r.stale) return
    lock.current = true
    setBusy(true)
    setMessage('正在读取并校验文件…')
    try {
      const response = await fetch(`/room-assets/${id}`, { signal: AbortSignal.timeout(20000) })
      if (!response.ok)
        throw Error(
          `下载失败，请检查MinIO连接。追踪编号：${response.headers.get('x-trace-id') ?? '未提供'}`,
        )
      const bytes = await response.arrayBuffer(),
        sha = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
          v.toString(16).padStart(2, '0'),
        ).join('')
      if (sha !== expected) throw Error('下载字节与资产登记SHA不一致，已停止保存。')
      const url = URL.createObjectURL(new Blob([bytes])),
        a = document.createElement('a')
      a.href = url
      a.download = `${r.source?.scene_code ?? 'scene'}-${r.source?.asset_version ?? 'asset'}-${id}.${kind === 'room_glb' ? 'glb' : 'png'}`
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setMessage('已核验SHA并交给浏览器保存。')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : '文件下载失败，请重新获取资源。')
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  const downloadable = r.assets.filter(
    (a) => a.uploaded && ['room_glb', 'room_preview'].includes(a.kind),
  )
  return (
    <section className="panel" id="registered-downloads">
      <div className="panel-heading">
        <h2>已登记房间资产下载</h2>
      </div>
      <div className="parameter-body">
        <p className="tiny muted">
          下载已登记GLB及检查图，不代表下载完整原始全屋扫描包；原始上传文件可在上传资产管理中下载。
        </p>
        {downloadable.map((a) => (
          <div className="asset-row" key={a.id}>
            <span>
              {a.kind === 'room_glb' ? '浏览器模型 GLB' : '房间检查图'} ·{' '}
              {(a.size_bytes / 1024 ** 2).toFixed(2)} MiB
            </span>
            <Button
              variant="outline"
              disabled={busy || r.status !== 'connected' || r.stale}
              onClick={() => void download(a.id, a.kind, a.sha256)}
            >
              下载资产 {a.id}
            </Button>
          </div>
        ))}
        {!downloadable.length && <p>当前没有可下载的已登记GLB或检查图。</p>}
        {message && <p role="status">{message}</p>}
      </div>
    </section>
  )
}
