import { useState, useRef, useEffect, useCallback, lazy, Suspense } from 'react'
import { Button } from '@/components/ui/button'
import { assetRequest, AssetRequestError } from './modelAssets'
import { SpatialReview } from './SpatialReview'
import type { BuildCapability } from './SceneBuild'
import { boundaryInput } from './spatialInput'
import { BoundaryDiagram } from './BoundaryDiagram'
import { recorder } from '@/lib/telemetry/operations'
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
      polygon?: number[][]
      configuration_sha256?: string
      created_at?: string
    }[]
  >([])
  const [text, setText] = useState(''),
    [confirmed, setConfirmed] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState('')
  const key = useRef<string | undefined>(undefined)
  const [previewVersion, setPreviewVersion] = useState<string>()
  const boundary = boundaryInput(text)
  const blocked = busy ? '正在执行当前操作，请等待结果。'
    : !processingEnabled ? '空间处理窗口关闭；可编辑本地草图和查询已有版本，不会提交CPU操作。'
      : boundary.error ?? (!confirmed ? '请确认本资产坐标和单位后再预检或保存。' : '')
  function restoreDraft() {
    recorder.record('draft_change', () => {
      try {
        const pending = JSON.parse(localStorage.getItem('burnscape.spatial.pending.' + assetId) ?? 'null')
        if (!pending) { setMessage('本浏览器没有该资产的待核对边界草稿。'); return }
        const body = JSON.parse(pending.body)
        const restored = JSON.stringify(body.polygon)
        if (body.coordinate_basis !== 'raw_obj_xy' || body.units !== 'metres' || !boundaryInput(restored).polygon) throw Error('invalid')
        setText(restored); setConfirmed(false)
        setMessage('已恢复原待核对边界，原键保留；请查询已有版本后核对，不会自动保存。')
      } catch { setMessage('待核对边界记录无效，请保留现场排查，不自动删除或重发。') }
    })
  }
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
    if (busy || !confirmed || !processingEnabled || !boundary.polygon) return
    setBusy(true)
    try {
      const payload = JSON.stringify({
        polygon: boundary.polygon,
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
    if (busy || !confirmed || !processingEnabled || !boundary.polygon) return
    setBusy(true)
    setMessage('')
    try {
      const polygon = boundary.polygon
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
        <ol className="processing-steps"><li>输入边界，检查本地草图</li><li>确认单位并执行CPU预检</li><li>保存版本，核验高度和落点</li><li>按指定核验记录构建BLEND／GLB</li></ol>
        <p className="tiny">按顺时针或逆时针输入3—64个顶点；首尾自动闭合。边界草图仅检查输入几何，真实裁切仍由后端执行。</p>
        <label className="field">
          房间边界JSON
          <textarea
            aria-label="新资产边界JSON"
            value={text}
            disabled={busy}
            aria-invalid={Boolean(text && boundary.error)}
            aria-describedby="boundary-feedback"
            onChange={(e) => {
              recorder.record('draft_change', () => setText(e.target.value))
              setConfirmed(false)
              setMessage('')
            }}
          />
        </label>
        <p id="boundary-feedback" className="action-explanation">{boundary.error ?? `${boundary.polygon!.length}个顶点 · XY投影面积 ${boundary.area!.toFixed(3)} 平方米（非实际可燃面积）`}</p>
        {boundary.polygon && <BoundaryDiagram polygon={boundary.polygon} />}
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
          disabled={Boolean(blocked)}
          aria-describedby="spatial-action-reason"
          onClick={() => void check()}
        >
          校验边界并预检裁切（CPU）
        </Button>
        <Button
          variant="outline"
          disabled={Boolean(blocked)}
          aria-describedby="spatial-action-reason"
          onClick={() => void save()}
        >
          保存新空间版本并生成派生OBJ（CPU）
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => void refreshVersions()}>
          重新查询空间版本
        </Button>
        <Button variant="outline" disabled={busy} onClick={restoreDraft}>恢复待核对边界草稿</Button>
        <p id="spatial-action-reason" className="action-explanation" role="status">{blocked || '可先预检；保存会生成新的配置版本和派生OBJ，不覆盖原始扫描。'}</p>
        <h4>已保存空间版本（{versions.length}）</h4>
        {!versions.length && <p className="empty-state">尚无已读取的空间版本。可先填写边界；保存需等待处理窗口开放。</p>}
        {versions.map((v) => (
          <article className="processing-result" key={v.version}>
            <code>{v.version}</code>
            {v.created_at && <p className="tiny">保存时间：{v.created_at}</p>}
            <p>派生三角形：{v.triangle_count} · 待空间审核 · 不可渲染</p>
            {v.polygon && boundaryInput(JSON.stringify(v.polygon)).polygon && <Button variant="outline" disabled={busy} onClick={() => recorder.record('draft_change', () => {
              setText(JSON.stringify(v.polygon)); setConfirmed(false); setMessage('已载入此版本边界作为本地草稿，未保存或覆盖任何版本。')
            })}>载入此版本边界作为草稿</Button>}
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
            <details><summary>派生文件与SHA（{v.outputs.length}）</summary>{v.outputs.map((f) => (
              <p key={f.path}>
                <a
                  href={`/api/model-assets/${assetId}/spatial-versions/${v.version}/files/${f.path.split('/').map(encodeURIComponent).join('/')}`}
                  download
                >
                  {f.path}
                </a>
                <code>{f.sha256}</code>
              </p>
            ))}</details>
          </article>
        ))}
        {message && <p role="status">{message}</p>}
      </div>
    </section>
  )
}
