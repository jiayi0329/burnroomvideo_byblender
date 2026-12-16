import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { assetRequest, AssetRequestError } from './modelAssets'
import { SceneBuild, type BuildCapability } from './SceneBuild'
import { heightInput } from './spatialInput'

type Point = { id: string; position: number[] }
type Review = {
  review_id: string
  height_m: number
  configuration: { floor_z_m: number; roof_z_m: number }
  counts: Record<string, number>
  points: (Point & { xy_membership: string; within_configured_height: boolean })[]
  ignition: { point_id: string; root_position: number[]; surface_position: number[] }
}
const messages: Record<string, string> = {
  spatial_point_schema_unsupported:
    '点位格式不支持：需要id+position[x,y,z]，或device+pose.translation。请核对源文件。',
  spatial_point_schema_ambiguous: '点位存在混合或冲突格式，不能自动猜测编号或坐标。',
  spatial_point_pose_invalid: '扫描点姿态无效；原始文件保留，不能继续核验。',
  spatial_point_position_invalid: '点位坐标无效，不能继续核验。',
  spatial_point_id_invalid_or_duplicate: '点位编号重复或无效，不能自动选择。',
  spatial_height_invalid: '屋顶必须高于参考地面0.2—20米，请核对原始Z坐标。',
  ignition_low_surface_not_found: '所选XY附近未找到参考地面Z±0.15米内的有效模型表面。',
  ignition_low_surface_ambiguous: '该XY存在多个不同高度表面，请重新核对参考地面或选择其他点位。',
  ignition_point_must_be_interior: '起火参考点必须明确在房间内部；门口边界点不自动归入内部。',
  spatial_processing_disabled: '空间核验写入入口尚未启用。',
  spatial_pending_configuration_changed:
    '存在结果未确认的原配置，请先查询记录；不能换配置重复提交。',
}

export function SpatialReview({
  assetId,
  version,
  enabled,
  buildCapability,
}: {
  assetId: string
  version: string
  enabled: boolean
  buildCapability?: BuildCapability
}) {
  const base = `/api/model-assets/${assetId}/spatial-versions/${version}/reviews`
  const slot = `burnscape.spatial.review.pending.${assetId}.${version}`
  const [points, setPoints] = useState<Point[]>([])
  const [reviews, setReviews] = useState<Review[]>([])
  const [floor, setFloor] = useState(''),
    [roof, setRoof] = useState(''),
    [point, setPoint] = useState('')
  const [tolerance, setTolerance] = useState('0.02')
  const [confirmed, setConfirmed] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState('')
  const heightError = heightInput(floor, roof, tolerance)
  const selectedPoint = points.find(p => p.id === point)
  const blocked = busy ? '正在读取或保存，请等待当前操作结束。'
    : !enabled ? '空间核验写入窗口关闭；仍可读取已有核验记录。'
      : heightError ?? (!selectedPoint ? '请先读取点位，再选择本资产的起火参考点。'
        : !confirmed ? '请确认坐标与工程假设后再保存核验。' : '')
  function failure(e: unknown) {
    setMessage(
      e instanceof AssetRequestError
        ? `${messages[e.code] ?? '核验失败，请查询原记录后处理。'}（${e.code}）追踪：${e.traceId ?? '未提供'}；请求：${e.requestId ?? '未提供'}`
        : '连接或本地记录读取失败，请查询原记录，不要换键重发。',
    )
  }
  async function load() {
    setBusy(true)
    setReviews([])
    setPoints([])
    try {
      const result = await assetRequest<{ reviews: Review[] }>(base)
      setReviews(result.reviews)
      const data = await assetRequest<{ points: Point[]; source_schema?: string }>(
        `/api/model-assets/${assetId}/spatial-points`,
      )
      setPoints(data.points)
      setMessage(
        data.source_schema === 'scanner_pose_device_v1'
          ? '已按旧扫描格式读取device编号和pose坐标；原始编号、坐标与姿态保留，源文件未改。尚未选择起火点，扫描Z不作为底座。'
          : '已读取上传点位和已保存核验记录；点位Z仅作扫描参考，不直接用作火源底座。',
      )
    } catch (e) {
      setPoints([])
      failure(e)
    } finally {
      setBusy(false)
    }
  }
  function restorePending() {
    try {
      const pending = JSON.parse(localStorage.getItem(slot) ?? 'null')
      if (!pending) {
        setMessage('当前浏览器没有该版本的待核对配置。')
        return
      }
      const saved = JSON.parse(pending.body)
      setFloor(String(saved.floor_z_m))
      setRoof(String(saved.roof_z_m))
      setTolerance(String(saved.boundary_tolerance_m))
      setPoint(saved.ignition_point_id)
      setConfirmed(false)
      setMessage('已恢复原待核对配置；请读取点位与记录，核对后复用原键，不会自动提交。')
    } catch {
      setMessage('本地待核对记录无效，请保留现场排查，不自动清除或重发。')
    }
  }
  async function save() {
    if (blocked) return
    setBusy(true)
    try {
      const body = JSON.stringify({
        confirmed: true,
        height_basis: 'engineering_assumption',
        floor_z_m: Number(floor),
        roof_z_m: Number(roof),
        boundary_tolerance_m: Number(tolerance),
        ignition_point_id: point,
      })
      const old = JSON.parse(localStorage.getItem(slot) ?? 'null')
      if (old && old.body !== body)
        throw new AssetRequestError('spatial_pending_configuration_changed')
      const pending = old ?? { key: crypto.randomUUID(), body }
      localStorage.setItem(slot, JSON.stringify(pending))
      const result = await assetRequest<Review>(base, {
        method: 'POST',
        signal: AbortSignal.timeout(300000),
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': pending.key },
        body,
      })
      localStorage.removeItem(slot)
      setReviews((existing) => [
        result,
        ...existing.filter((r) => r.review_id !== result.review_id),
      ])
      setConfirmed(false)
      setMessage('空间核验记录已独立保存，尚非人工审核通过，不开放渲染。')
    } catch (e) {
      if (e instanceof AssetRequestError && e.status === 422) localStorage.removeItem(slot)
      failure(e)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="spatial-review">
      <h4>点位、工程层高与起火落点核验</h4>
      <p>
        这是人工指定的假设场景配置，不是实测层高或空间审核结论。先读取该资产点位，不沿用Room8或22号点。
      </p>
      <p className="action-explanation">顺序：读取点位 → 填写工程高度 → 选择参考点XY → 保存后查看低位表面投影。扫描点的Z不会直接作为火源底座。</p>
      <Button variant="outline" disabled={busy} onClick={() => void load()}>
        读取点位与已保存核验
      </Button>
      <Button variant="outline" disabled={busy} onClick={restorePending}>
        恢复原待核对配置
      </Button>
      <fieldset disabled={busy} onChange={() => setConfirmed(false)}>
        <label className="field">
          参考地面原始Z（米）
          <input
            aria-label="参考地面Z"
            type="number"
            step="any"
            value={floor}
            onChange={(e) => setFloor(e.target.value)}
          />
        </label>
        <label className="field">
          假设屋顶原始Z（米）
          <input
            aria-label="假设屋顶Z"
            type="number"
            step="any"
            value={roof}
            onChange={(e) => setRoof(e.target.value)}
          />
        </label>
        <label className="field">
          边界判定容差（米，0.001—0.1）
          <input
            aria-label="边界判定容差"
            type="number"
            step="0.001"
            min="0.001"
            max="0.1"
            value={tolerance}
            onChange={(e) => setTolerance(e.target.value)}
          />
        </label>
        <label className="field">
          起火参考扫描点（只取XY）
          <select
            aria-label="起火参考扫描点"
            value={point}
            disabled={points.length === 0}
            onChange={(e) => setPoint(e.target.value)}
          >
            <option value="">请选择该资产自己的点位</option>
            {points.map((p) => (
              <option key={p.id} value={p.id}>
                {p.id} · XYZ {p.position.join(', ')}
              </option>
            ))}
          </select>
        </label>
      </fieldset>
      <div className="configuration-summary" aria-label="空间核验提交摘要">
        <p>{heightError ?? `假设净高：${(Number(roof) - Number(floor)).toFixed(3)} 米（屋顶Z − 地面Z，人工工程假设）`}</p>
        <p>{selectedPoint ? `参考点 ${selectedPoint.id} · XY ${selectedPoint.position.slice(0, 2).join(', ')}；有效低位落点须等待后端表面核验。` : '尚未选择本资产起火参考点。'}</p>
      </div>
      <label className="confirmation">
        <input
          type="checkbox"
          checked={confirmed}
          disabled={busy}
          onChange={(e) => setConfirmed(e.target.checked)}
        />
        我已核对本资产坐标和工程假设；起火点需投影到有效低位表面，单点检查不代表完整穿模检查通过
      </label>
      <Button
        variant="outline"
        disabled={Boolean(blocked)}
        aria-describedby={`review-action-${version}`}
        onClick={() => void save()}
      >
        核验并保存空间上下文（CPU）
      </Button>
      <p id={`review-action-${version}`} className="action-explanation">{blocked || '配置完整；保存将进行点位归属与低位表面检查，不代表人工审核通过。'}</p>
      {message && <p role="status">{message}</p>}
      {reviews.map((r) => (
        <article className="processing-result" key={r.review_id}>
          <code>{r.review_id}</code>
          <p>
            假设层高 {r.height_m} 米 · 内部 {r.counts.interior} / 边界 {r.counts.boundary} / 外部{' '}
            {r.counts.outside}
          </p>
          <dl className="data-list"><div><dt>参考地面Z</dt><dd>{r.configuration.floor_z_m} 米</dd></div><div><dt>假设屋顶Z</dt><dd>{r.configuration.roof_z_m} 米 · 工程假设</dd></div><div><dt>人工空间审核</dt><dd>尚未记录通过</dd></div></dl>
          <p>
            起火参考 {r.ignition.point_id}；有效表面 XYZ {r.ignition.surface_position.join(', ')}
            ；候选底座 XYZ {r.ignition.root_position.join(', ')}。待人工空间审核，不可渲染。
          </p>
          <details>
            <summary>查看点位归属与高度检查</summary>
            <ul>
              {r.points.map((p) => (
                <li key={p.id}>
                  {p.id}：
                  {
                    { interior: '内部', boundary: '边界（不自动归入内部）', outside: '外部' }[
                      p.xy_membership
                    ]
                  }
                  ；扫描点Z{p.within_configured_height ? '位于' : '超出'}假设高度范围
                </li>
              ))}
            </ul>
          </details>
          <a href={`${base}/${r.review_id}`} download={`${r.review_id}.json`}>
            下载空间核验报告
          </a>
          {buildCapability?.api_available ? (
            <SceneBuild
              assetId={assetId}
              version={version}
              reviewId={r.review_id}
              capability={buildCapability}
            />
          ) : (
            <p>BLEND／GLB场景构建接口尚未就绪。</p>
          )}
        </article>
      ))}
    </section>
  )
}
