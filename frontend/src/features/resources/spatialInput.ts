export type XY = [number, number]
export type BoundaryInput = { polygon?: XY[]; error?: string; area?: number }

// Local input assistance only. The backend remains the authority for clipping and geometry checks.
export function boundaryInput(text: string): BoundaryInput {
  if (!text.trim()) return { error: '请填写本资产的XY边界，至少3个、最多64个顶点。' }
  let value: unknown
  try { value = JSON.parse(text) } catch { return { error: 'JSON格式错误：请使用二维数组 [[x,y],…]，坐标之间用英文逗号分隔。' } }
  if (!Array.isArray(value) || value.length < 3 || value.length > 64)
    return { error: '边界需要3—64个顶点；不重复填写首点，系统会自动闭合。' }
  if (value.some(p => !Array.isArray(p) || p.length !== 2 || p.some(v => typeof v !== 'number' || !Number.isFinite(v) || Math.abs(v) > 3.4e38)))
    return { error: '每个顶点必须是两个有限数值 [x,y]，不能包含字符串或第三个Z坐标。' }
  const polygon = value as XY[]
  if (new Set(polygon.map(p => JSON.stringify(p))).size !== polygon.length)
    return { error: '存在重复顶点。无需重复首点；请删除重复坐标。' }
  const cross = (a: XY, b: XY, c: XY) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
  const on = (a: XY, b: XY, p: XY) => Math.abs(cross(a, b, p)) <= 1e-9 && [0, 1].every(k => p[k] >= Math.min(a[k], b[k]) - 1e-9 && p[k] <= Math.max(a[k], b[k]) + 1e-9)
  for (let i = 0; i < polygon.length; i++) {
    const a = polygon[i], b = polygon[(i + 1) % polygon.length]
    for (let j = i + 1; j < polygon.length; j++) {
      if (j === i + 1 || (i === 0 && j === polygon.length - 1)) continue
      const c = polygon[j], d = polygon[(j + 1) % polygon.length]
      if (on(a, b, c) || on(a, b, d) || on(c, d, a) || on(c, d, b) ||
        (cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0))
        return { error: '边界存在交叉或接触，请按房间轮廓顺序排列顶点。' }
    }
  }
  const area = Math.abs(polygon.reduce((sum, p, i) => {
    const q = polygon[(i + 1) % polygon.length]
    return sum + p[0] * q[1] - q[0] * p[1]
  }, 0)) / 2
  if (!Number.isFinite(area) || area <= 1e-9) return { error: '边界面积接近零，请检查坐标与顶点顺序。' }
  return { polygon, area }
}

export function heightInput(floor: string, roof: string, tolerance: string): string | undefined {
  if (!floor.trim() || !roof.trim()) return '请填写参考地面Z和假设屋顶Z；不会自动填入Room8高度。'
  const f = Number(floor), r = Number(roof), t = Number(tolerance)
  if (![f, r].every(v => Number.isFinite(v) && Math.abs(v) <= 1e6)) return '地面与屋顶Z必须是−1000000至1000000米内的有限数值。'
  if (r - f < .2 || r - f > 20) return '假设净高须为0.2—20米，屋顶必须高于参考地面。'
  if (!tolerance.trim() || !Number.isFinite(t) || t < .001 || t > .1) return '边界容差须为0.001—0.1米。'
}
