import { afterEach, expect, it, vi } from 'vitest'
import { webcrypto, createHash } from 'node:crypto'
import { pendingDiagnostic } from './pendingDiagnostic'
import { submissionSlot, v15Payload } from './submission'

afterEach(() => vi.unstubAllGlobals())
it('只读导出原键SHA和配置，不输出原键、不清除存储、不请求API', async () => {
  const pending = {
    key: 'fixture-original-key',
    payload: v15Payload({
      scene_code: 'fixture',
      room_id: 'Room8',
      asset_version: 'fixture-v',
      layout_version_id: 7,
    }),
  }
  const getItem = vi.fn((name: string) =>
    name === submissionSlot ? JSON.stringify(pending) : null,
  )
  const setItem = vi.fn()
  Object.defineProperty(window, 'localStorage', { configurable: true, value: { getItem, setItem } })
  const fetcher = vi.fn()
  vi.stubGlobal('fetch', fetcher)
  vi.stubGlobal('crypto', webcrypto)
  const result = await pendingDiagnostic()
  expect(result.key_sha256).toBe(createHash('sha256').update(pending.key).digest('hex'))
  expect(result.payload).toEqual(pending.payload)
  expect(result.record_state).toBe('valid')
  expect(JSON.stringify(result)).not.toContain(pending.key)
  expect(result.creates_or_retries_task).toBe(false)
  expect(result.changes_storage).toBe(false)
  expect(setItem).not.toHaveBeenCalled()
  expect(fetcher).not.toHaveBeenCalled()
})

it('记录缺失或格式异常仍可导出诊断，不暴露原始存储内容', async () => {
  for (const raw of [null, 'sensitive-invalid-json-fixture']) {
    const setItem = vi.fn()
    Object.defineProperty(window, 'localStorage', {
      configurable: true,
      value: { getItem: () => raw, setItem },
    })
    const result = await pendingDiagnostic()
    expect(result.record_state).toBe(raw === null ? 'missing' : 'invalid_format')
    expect(result.key_sha256).toBeNull()
    expect(result.payload).toBeNull()
    expect(result.browser_origin).toBe(window.location.origin)
    expect(JSON.stringify(result)).not.toContain('sensitive-invalid-json-fixture')
    expect(setItem).not.toHaveBeenCalled()
  }
})

it('存储访问被拒绝时导出限制原因，不伪称没有旧记录', async () => {
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    value: {
      getItem: () => {
        throw new Error('blocked')
      },
    },
  })
  const result = await pendingDiagnostic()
  expect(result.record_state).toBe('storage_unavailable')
  expect(result.key_sha256).toBeNull()
  expect(result.changes_storage).toBe(false)
})
