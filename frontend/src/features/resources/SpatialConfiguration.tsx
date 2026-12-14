import { useState, useRef, useEffect, useCallback, lazy, Suspense } from 'react'
import { Button } from '@/components/ui/button'
import { assetRequest, AssetRequestError } from './modelAssets'
import { SpatialReview } from './SpatialReview'
import type { BuildCapability } from './SceneBuild'
const DerivedPreview = lazy(() => import('./ScanObjPreview'))
export function SpatialConfiguration({
  assetId,
  processingEnabled = true,
  contextAvailable = false,
  buildCapability,
}: {
  assetId: string
  processingEnabled?: boolean
  contextAvailable?: boolean
  buildCapability?: BuildCapability
}) {
  const [versions, setVersions] = useState<
    {
      version: string
      triangle_count: number
      obj_path?: string
      mtl_path?: string
      outputs: { path: string; sha256: string }[]
    }[]
  >([])
  const [text, setText] = useState(''),
    [confirmed, setConfirmed] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState('')
  const key = useRef<string | undefined>(undefined)
  const [previewVersion, setPreviewVersion] = useState<string>()
  const refreshVersions = useCallback(async () => {
    try {
      const result = await assetRequest<{ versions: typeof versions }>(
        `/api/model-assets/${assetId}/spatial-versions`,
      )
      setVersions(result.versions)
    } catch {
      setVersions([])
      setMessage('空间版本列表暂不可用，请重新查询。')
    }
  }, [assetId])
  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (active) void refreshVersions()
    })
    return () => {
      active = false
    }
  }, [refreshVersions])
  async function save() {
    if (busy || !confirmed || !processingEnabled) return
    setBusy(true)
    try {
      const payload = JSON.stringify({
        polygon: JSON.parse(text),
        coordinate_basis: 'raw_obj_xy',
        units: 'metres',
        confirmed,
      })
      const slot = 'burnscape.spatial.pending.' + assetId
      const saved = JSON.parse(window.localStorage.getItem(slot) ?? 'null')
      if (saved && saved.body !== payload)
        throw new AssetRequestError('spatial_pending_configuration_changed')
      const pending = saved ?? { key: crypto.randomUUID(), body: payload }
      window.localStorage.setItem(slot, JSON.stringify(pending))
      key.current = pending.key
      await assetRequest(`/api/model-assets/${assetId}/spatial-versions`, {
        method: 'POST',
        signal: AbortSignal.timeout(300000),
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': pending.key },
        body: payload,
      })
      window.localStorage.removeItem(slot)
      key.current = undefined
      setMessage('独立空间版本与派生OBJ已保存，尚未审核，不可提交渲染。')
      await refreshVersions()
    } catch (e) {
      if (e instanceof AssetRequestError && e.status === 422) {
        window.localStorage.removeItem('burnscape.spatial.pending.' + assetId)
        key.current = undefined
        setMessage(`输入校验未通过：${e.code}；未保存版本，请修改边界后重新确认。`)
        return
      }
      setMessage(
        e instanceof AssetRequestError
          ? `保存未确认：${e.code}；请查询原版本，不要换键重试。`
          : '边界JSON无效或服务连接中断。',
      )
    } finally {
      setBusy(false)
    }
  }
  async function check() {
    if (!processingEnabled) return
    setBusy(true)
    setMessage('')
    try {
      const polygon = JSON.parse(text)
      const result = await assetRequest<{
        triangle_count: number
        retained_source_face_count: number
      }>(`/api/model-assets/${assetId}/spatial-preview`, {
        method: 'POST',
        signal: AbortSignal.timeout(300000),
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          polygon,
          coordinate_basis: 'raw_obj_xy',
          units: 'metres',
          confirmed,
        }),
      })
      setMessage(
        `CPU裁切预检完成：保留原面 ${result.retained_source_face_count}，输出三角形 ${result.triangle_count}。尚未保存空间配置或生成房间资产，不代表空间审核通过。`,
      )
    } catch (e) {
      setMessage(
        e instanceof AssetRequestError
          ? `空间预检失败：${e.code}；追踪 ${e.traceId ?? '未提供'}`
          : '边界必须是有效的JSON二维坐标数组，请检查后重试。',
      )
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="panel spatial-configuration">
      <div className="panel-heading">
        <h3>新扫描资产空间配置预检</h3>
      </div>
      <div className="parameter-body">
        <p>请填写该模型自己的原始OBJ XY边界。没有默认坐标、默认层高或默认起火点。</p>
        <label className="field">
          房间边界JSON
          <textarea
            aria-label="新资产边界JSON"
            value={text}
            disabled={busy}
            onChange={(e) => {
              setText(e.target.value)
              setConfirmed(false)
              setMessage('')
            }}
          />
        </label>
        <label className="confirmation">
          <input
            type="checkbox"
            checked={confirmed}
            disabled={busy}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          我已核对该模型以米为单位，使用原始OBJ XY平面，不套用Room8数据
        </label>
        <Button
          variant="outline"
          disabled={busy || !confirmed || !text || !processingEnabled}
          onClick={() => void check()}
        >
          校验边界并预检裁切（CPU）
        </Button>
        <Button
          variant="outline"
          disabled={busy || !confirmed || !text || !processingEnabled}
          onClick={() => void save()}
        >
          保存新空间版本并生成派生OBJ（CPU）
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => void refreshVersions()}>
          重新查询空间版本
        </Button>
        {!processingEnabled && <p role="status">CPU处理入口未启用，仅可查询已有版本。</p>}
        {versions.map((v) => (
          <div key={v.version}>
            <code>{v.version}</code>
            <p>派生三角形：{v.triangle_count} · 待空间审核 · 不可渲染</p>
            {contextAvailable ? (
              <SpatialReview
                assetId={assetId}
                version={v.version}
                enabled={processingEnabled}
                buildCapability={buildCapability}
              />
            ) : (
              <p>点位、层高与起火落点核验接口尚未就绪。</p>
            )}
            {v.obj_path && v.mtl_path && (
              <>
                <Button
                  variant="outline"
                  onClick={() =>
                    setPreviewVersion(previewVersion === v.version ? undefined : v.version)
                  }
                >
                  查看此版本裁切结果
                </Button>
                {previewVersion === v.version && (
                  <Suspense fallback={<p>正在加载派生模型…</p>}>
                    <DerivedPreview
                      objUrl={`/api/model-assets/${assetId}/spatial-versions/${v.version}/files/${v.obj_path.split('/').map(encodeURIComponent).join('/')}`}
                      mtlUrl={`/api/model-assets/${assetId}/spatial-versions/${v.version}/files/${v.mtl_path.split('/').map(encodeURIComponent).join('/')}`}
                    />
                  </Suspense>
                )}
              </>
            )}
            <a
              href={`/api/model-assets/${assetId}/spatial-versions/${v.version}`}
              download={`${v.version}-report.json`}
            >
              下载处理报告
            </a>
            {v.outputs.map((f) => (
              <p key={f.path}>
                <a
                  href={`/api/model-assets/${assetId}/spatial-versions/${v.version}/files/${f.path.split('/').map(encodeURIComponent).join('/')}`}
                  download
                >
                  {f.path}
                </a>
                <code>{f.sha256}</code>
              </p>
            ))}
          </div>
        ))}
        {message && <p role="status">{message}</p>}
      </div>
    </section>
  )
}
