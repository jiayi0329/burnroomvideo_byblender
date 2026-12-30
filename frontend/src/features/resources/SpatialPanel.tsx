import { useEffect, useState } from 'react'
import { createApiClient, ApiError } from '@/lib/api/client'
import { useResources } from './context'
import { recorder } from '@/lib/telemetry/operations'
export interface Spatial {
  file_job_id: string
  boundary: { polygon_raw_xy: number[][]; floor_z: number }
  ignition: { device: number; position_raw_xyz: number[] }
  members: { interior: number[]; boundary: number[] }
  source: { glb_sha256: string }
}
export function SpatialPanel({ summary = false, onChecked, onVerified }: { summary?: boolean; onChecked?: (ready: boolean) => void; onVerified?: (data: Spatial) => void }) {
  const r = useResources()
  return (
    <SpatialContent
      summary={summary}
      onChecked={onChecked}
      onVerified={onVerified}
      key={[r.source?.scene_code, r.source?.asset_version, r.spatialEnabled, r.lastUpdated].join(
        '/',
      )}
    />
  )
}
function SpatialContent({ summary, onChecked, onVerified }: { summary: boolean; onChecked?: (ready: boolean) => void; onVerified?: (data: Spatial) => void }) {
  const r = useResources(),
    [state, setState] = useState<{ data?: Spatial; error?: string; trace?: string }>({}),
    [retry, setRetry] = useState(0)
  const job = r.jobs
    .filter(
      (j) =>
        j.preset === 'final' && j.technical_complete && j.asset_version === r.source?.asset_version,
    )
    .sort((a, b) => a.job_id.localeCompare(b.job_id))[0]
  const scene = r.source?.scene_code,
    version = r.source?.asset_version,
    glb = r.assets.find((a) => a.kind === 'room_glb')?.sha256
  useEffect(() => {
    onChecked?.(false)
    if (summary && retry === 0) return
    if (!r.spatialEnabled || !scene || !job) return
    const controller = new AbortController()
    const api = createApiClient({ enabled: true })
    void api
      .read<Record<string, unknown>>(
        `/api/room-jobs/${job.job_id}/spatial-context?scene_code=${scene}`,
        { signal: controller.signal },
      )
      .then((raw) => {
        const d = raw as unknown as Spatial
        if (
          raw.verified !== true ||
          raw.verification_scope !== 'file_consistency_only' ||
          raw.scene_code !== scene ||
          raw.room_id !== 'Room8' ||
          raw.asset_version !== version ||
          d.file_job_id !== job.job_id ||
          !glb ||
          !/^[a-f0-9]{64}$/.test(glb) ||
          d.source.glb_sha256 !== glb ||
          !Array.isArray(d.boundary.polygon_raw_xy) ||
          d.boundary.polygon_raw_xy.length < 3 ||
          d.boundary.polygon_raw_xy.length > 128 ||
          !d.boundary.polygon_raw_xy.every(
            (p) => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite),
          ) ||
          !Number.isFinite(d.boundary.floor_z) ||
          !Array.isArray(d.members.interior) ||
          !Array.isArray(d.members.boundary) ||
          !d.members.interior.includes(d.ignition.device) ||
          new Set([...d.members.interior, ...d.members.boundary]).size !==
            d.members.interior.length + d.members.boundary.length ||
          r.points.length !== d.members.interior.length + d.members.boundary.length ||
          !r.points.every((p) => [...d.members.interior, ...d.members.boundary].includes(p.device))
        )
          throw Error('contract')
        const p = r.points.find((p) => p.device === d.ignition.device)
        if (!p || ![p.x, p.y, p.z].every((n, i) => n === d.ignition.position_raw_xyz[i]))
          throw Error('point')
        if (!controller.signal.aborted) { setState({ data: d }); onChecked?.(true); onVerified?.(d) }
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          setState({
            error: e instanceof ApiError ? e.message : '摘要与当前资产/点位不一致，拒绝绘制。',
            trace: e instanceof ApiError ? e.traceId : undefined,
          })
      })
    return () => controller.abort()
  }, [r.spatialEnabled, r.points, scene, version, glb, job, retry, summary, onChecked, onVerified])
  const d = state.data,
    ring = d?.boundary.polygon_raw_xy,
    xs = ring?.map((p) => p[0]) ?? [],
    ys = ring?.map((p) => p[1]) ?? [],
    x = Math.min(...xs),
    y = Math.max(...ys),
    width = ring ? Math.max(Math.max(...xs) - x, 0.1) : 1,
    height = ring ? Math.max(y - Math.min(...ys), 0.1) : 1,
    span = Math.max(width, height, 1),
    padding = span * 0.06
  const knownPreset = scene === 'KK-EEz16cmU14' && version === '20261102T025550Z-7f677509'
  const loading = summary && retry > 0 && !d && !state.error && r.spatialEnabled && Boolean(job)
  const values = [
    ['房间边界', d ? `${d.boundary.polygon_raw_xy.length}个顶点（已有配置）` : ''],
    ['参考地面高度', d ? `${d.boundary.floor_z}米（工程参考）` : ''],
    ['工程屋顶高度', d ? knownPreset ? '1.85米（视频预设，非实测）' : '未提供' : ''],
    ['工程净高', d ? knownPreset ? `${(1.85 - d.boundary.floor_z).toFixed(2)}米（工程值，非实测）` : '未提供' : ''],
    ['扫描点位', d ? `${d.members.interior.length}个内部点，${d.members.boundary.length}个边界点` : ''],
    ['起火参考区域', d ? `${d.ignition.device}号点对应区域（已有配置）` : ''],
    ['自动地板／顶面识别', d ? '暂不支持' : ''],
    ['实测净高', d ? '未提供' : ''],
    ['火源低位落点／穿模', d ? '本次未检测' : ''],
  ]
  if (summary) return <section className="spatial-check-form" aria-label="空间检查项目与结果">
    <h3>空间检测</h3>
    <button disabled={loading || !r.spatialEnabled || !job || r.status !== 'connected' || r.stale}
      onClick={() => recorder.record('resource_refresh', () => { onChecked?.(false); setState({}); setRetry(v => v + 1) })}>
      {loading ? '检测中…' : '一键检测'}
    </button>
    <div className="spatial-check-fields">{values.slice(0, 6).map(([label, value]) => <label key={label}>{label}<input aria-label={label} type="text" value={value} readOnly /></label>)}</div>
    <details className="spatial-extra"><summary>更多检测项目</summary><div className="spatial-check-fields">{values.slice(6).map(([label, value]) => <label key={label}>{label}<input aria-label={label} type="text" value={value} readOnly /></label>)}</div></details>
    {state.error && <p role="alert">空间信息检查失败，请重试。未使用其他模型的数据。</p>}
    {(!r.spatialEnabled || !job) && <p role="status">{!r.spatialEnabled ? '空间信息服务暂不可用。' : '当前模型尚无可读取的空间配置。'}</p>}
  </section>
  return (
    <section className="panel" aria-label={summary ? '空间检查项目与结果' : '已归档空间核验'}>
      <div className="panel-heading">
        <h2>{summary ? '空间信息' : '已归档边界与历史起火点'}</h2>
        <button
          className="ui-button button-outline"
          disabled={!r.spatialEnabled || (summary && (!job || r.status !== 'connected' || r.stale))}
          onClick={() => recorder.record('resource_refresh', () => {
            setState({})
            setRetry((v) => v + 1)
          })}
        >
          {summary ? '刷新空间信息' : '重新读取空间摘要'}
        </button>
      </div>
      {!r.spatialEnabled ? (
        <p className="panel-note">{summary ? '空间信息读取服务尚未就绪。' : '待空间摘要部署与线上只读验收后启用，不用下载副本冒充API响应。'}</p>
      ) : !job ? (
        <p className="panel-note">当前版本没有可核验的已归档正式任务。</p>
      ) : state.error ? (
        <p role="alert" className="panel-note">
          {summary ? '空间信息读取失败，请刷新重试。' : `${state.error} ${state.trace ?? ''}`}
        </p>
      ) : !d ? (
        <p role="status" className="panel-note">
          正在核验空间摘要…
        </p>
      ) : (
        <details open={!summary}>
          <summary>查看边界、点位与数据来源</summary>
          <svg
            role="img"
            aria-label="已核验Room8边界与真实点位"
            viewBox={`${x - padding} ${-y - padding} ${width + padding * 2} ${height + padding * 2}`}
            style={{ width: '100%', height: 300 }}
          >
            <polygon
              points={ring!.map((p) => `${p[0]},${-p[1]}`).join(' ')}
              fill="#253749"
              stroke="#9dafc3"
              strokeWidth={span * 0.006}
            />
            {r.points.map((p) => (
              <g key={p.device}>
                <title>{`点位${p.device} · ${d.members.interior.includes(p.device) ? '内部点' : '边界/门口点'}${p.device === d.ignition.device ? ' · 历史起火点（只读）' : ''}`}</title>
                <circle
                  cx={p.x}
                  cy={-p.y}
                  r={span * 0.015}
                  fill={
                    p.device === d.ignition.device
                      ? '#ffe29c'
                      : d.members.interior.includes(p.device)
                        ? '#ff803d'
                        : '#8ec6ed'
                  }
                />
                <text x={p.x + span * 0.025} y={-p.y} fill="white" fontSize={span * 0.035}>
                  {p.device}
                </text>
              </g>
            ))}
          </svg>
          <p className="panel-note">
            {ring!.length}顶点 · {d.members.interior.length}内部点 · {d.members.boundary.length}
            边界/门口点 · 历史起火点{d.ignition.device}（只读存档配置）。工程地板
            {d.boundary.floor_z}米，不代表真实建筑语义。
          </p>
          <p className="panel-note">
            内部点：{d.members.interior.join('、')}。边界/门口点：{d.members.boundary.join('、')}。
            归属来自冻结资产与历史任务的文件核验，不等同于逐点人工标注。
          </p>
          <p className="panel-note">
            归档任务：<code>{d.file_job_id}</code>
          </p>
        </details>
      )}
    </section>
  )
}
