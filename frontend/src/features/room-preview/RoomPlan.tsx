import type { Spatial } from '@/features/resources/SpatialPanel'

/** A boundary plan from verified spatial data, not a surveyed architectural floor plan. */
export function RoomPlan({ data }: { data?: Spatial }) {
  if (!data) return <p role="status">请先完成空间检测或保存房间边界。</p>
  const ring = data.boundary.polygon_raw_xy
  const xs = ring.map(p => p[0]), ys = ring.map(p => p[1])
  const x = Math.min(...xs), y = Math.min(...ys)
  const width = Math.max(...xs) - x, height = Math.max(...ys) - y
  const scale = Math.max(width, height, 1), pad = scale * .12
  const [ix, iy] = data.ignition.position_raw_xyz
  return <div className="room-plan">
    <svg role="img" aria-label="房间边界与起火参考区域" viewBox={`${x-pad} ${-y-height-pad} ${width+2*pad} ${height+2*pad}`}>
      <polygon points={ring.map(p => `${p[0]},${-p[1]}`).join(' ')} fill="#243746" stroke="#9eb4c6" strokeWidth={scale*.005} />
      <circle cx={ix} cy={-iy} r={scale*.02} fill="#ff624d"><title>起火参考区域</title></circle>
      <text x={ix+scale*.03} y={-iy} fontSize={scale*.035} fill="#ffad9e">起火参考区域</text>
    </svg>
    <p>房间边界示意 · 红色：起火参考区域</p>
    <p>传播路径尚未配置</p>
  </div>
}
