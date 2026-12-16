import { expect, it } from 'vitest'
import { boundaryInput, heightInput } from './spatialInput'

it('本地边界检查支持凹边界与任意方向，不代替服务端核验', () => {
  const p = [[-2, -1], [2, -1], [2, 1], [0, 0], [-2, 1]]
  const result = boundaryInput(JSON.stringify(p))
  expect(result.polygon).toEqual(p)
  expect(result.area).toBe(6)
  expect(boundaryInput(JSON.stringify([...p].reverse())).area).toBe(6)
})
it('阻止无效JSON、空边界、重复首点、自交和退化输入', () => {
  for (const value of ['', 'not json', '[]', '[[0,0],[1,1]]', '[[0,0],[1,0],[0,0]]',
    '[[0,0],[2,2],[0,2],[2,0]]', '[[0,0],[1,0],[2,0]]', '[[0,0],[1,0],[0,"1"]]',
    JSON.stringify(Array.from({ length: 65 }, (_, i) => [i, i]))]) {
    expect(boundaryInput(value).polygon).toBeUndefined()
    expect(boundaryInput(value).error).toBeTruthy()
  }
})
it('候选净高只按人工原始Z差计算，检查范围与容差', () => {
  expect(heightInput('-1.3', '1.85', '0.02')).toBeUndefined()
  for (const [f, r, t] of [['', '2', '.02'], ['0', '0', '.02'], ['2', '1', '.02'],
    ['0', '21', '.02'], ['0', '2', '.2'], ['NaN', '2', '.02'], ['0', '2', '']]) {
    expect(heightInput(f, r, t)).toBeTruthy()
  }
})
