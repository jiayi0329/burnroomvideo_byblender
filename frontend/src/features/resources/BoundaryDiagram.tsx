import type { XY } from './spatialInput'

export function BoundaryDiagram({ polygon }: { polygon: XY[] }) {
  const xs = polygon.map(p => p[0]), ys = polygon.map(p => p[1])
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys)
  const span = Math.max(maxX - minX, maxY - minY), pad = span * .14
  return <figure className="boundary-diagram">
    <svg role="img" aria-label="当前输入的XY边界草图" viewBox={`${minX - pad} ${-maxY - pad} ${maxX - minX + pad * 2} ${maxY - minY + pad * 2}`}>
      <polygon points={polygon.map(p => `${p[0]},${-p[1]}`).join(' ')} fill="#253f50" stroke="#ff9b64" strokeWidth={span * .008} />
      {polygon.map((p, i) => <g key={i}><circle cx={p[0]} cy={-p[1]} r={span * .015} fill="#ffe29c" /><text x={p[0] + span * .025} y={-p[1]} fontSize={span * .04} fill="#e7ebf0">{i + 1}</text></g>)}
    </svg>
    <figcaption>本地输入草图 · X向右，Y向上；不代表已与扫描表面对齐，也不代表空间核验通过。</figcaption>
  </figure>
}
