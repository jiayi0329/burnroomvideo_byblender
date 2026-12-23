import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Context, empty } from '@/features/resources/context'
import { WorkbenchGenerate } from './WorkbenchGenerate'
import { verifyPreviousTask } from './workbenchSubmission'
import { controlledDefaults } from './controlled'
import { v15Payload, submissionSlot, restoreSubmission } from './submission'

const source = { scene_code: 'TEST', room_id: 'Room8', asset_version: 'version-a', layout_version_id: 1, database_room_id: 1 }
let original = ''
beforeEach(() => {
  const storage = new Map<string, string>()
  vi.stubGlobal('localStorage', { getItem: (key: string) => storage.get(key) ?? null, setItem: (key: string, value: string) => storage.set(key, value), clear: () => storage.clear() })
  original = JSON.stringify({ key: 'original-task-key', job_id: 'old-job', payload: v15Payload(source) })
  localStorage.setItem(submissionSlot, original)
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
function ui() { return <MemoryRouter><Context.Provider value={{ ...empty, status: 'connected', source, v15Enabled: true }}><WorkbenchGenerate profile="v15" parameters={controlledDefaults} confirmed /></Context.Provider></MemoryRouter> }

it.each(['awaiting_visual_review', 'failed', 'interrupted'])('结束状态%s允许新任务且归档旧键，新键独立', async state => {
  let posts = 0, reads = 0
  vi.stubGlobal('fetch', vi.fn<typeof fetch>(async (_path, init) => {
    if (init?.method === 'POST') {
      posts++
      expect(localStorage.getItem(`${submissionSlot}.completed.old-job`)).toBe(original)
      expect(JSON.parse(localStorage.getItem(submissionSlot)!).key).not.toBe('original-task-key')
      return new Response(JSON.stringify({ job_id: 'new-job', scene_code: 'TEST', room_id: 'Room8' }))
    }
    reads++
    return new Response(JSON.stringify({ job_id: 'old-job', scene_code: 'TEST', room_id: 'Room8', runtime_state: state }))
  }))
  render(ui()); fireEvent.click(screen.getByRole('button', { name: '生成视频' }))
  await screen.findByRole('dialog'); fireEvent.click(screen.getByRole('button', { name: '确认生成' }));
  await waitFor(() => expect(restoreSubmission()?.job_id).toBe('new-job'))
  expect(reads).toBe(2); expect(posts).toBe(1)
})

it.each(['created', 'preparing', 'rendering', 'encoding', 'unknown'])('状态%s阻止创建新请求', async state => {
  const fetcher = vi.fn(async () => new Response(JSON.stringify({ job_id: 'old-job', scene_code: 'TEST', room_id: 'Room8', runtime_state: state })))
  vi.stubGlobal('fetch', fetcher)
  render(ui()); fireEvent.click(screen.getByRole('button', { name: '生成视频' }))
  await screen.findByRole('alert'); expect(screen.queryByRole('dialog')).toBeNull()
  expect(localStorage.getItem(submissionSlot)).toBe(original); expect(fetcher).toHaveBeenCalledTimes(1)
})

it('网络失败保留旧记录；同ID不同来源拒绝作为终态证据', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })))
  await expect(verifyPreviousTask(new AbortController().signal)).rejects.toThrow()
  expect(localStorage.getItem(submissionSlot)).toBe(original)
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ job_id: 'old-job', scene_code: 'OTHER', room_id: 'Room8', runtime_state: 'failed' }))))
  await expect(verifyPreviousTask(new AbortController().signal)).rejects.toThrow()
})

it('空白或损坏的原记录不能当成首次提交', async () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  for (const raw of ['', '{broken']) {
    localStorage.setItem(submissionSlot, raw)
    await expect(verifyPreviousTask(new AbortController().signal)).rejects.toThrow('结果尚未确认')
    expect(localStorage.getItem(submissionSlot)).toBe(raw)
  }
  expect(fetcher).not.toHaveBeenCalled()
})

it('弹窗确认前其他标签改了记录时，不替换新记录', async () => {
  const other = original.replace('original-task-key', 'other-task-key')
  const fetcher = vi.fn<typeof fetch>(async () => {
    localStorage.setItem(submissionSlot, other)
    return new Response(JSON.stringify({ job_id: 'old-job', scene_code: 'TEST', room_id: 'Room8', runtime_state: 'failed' }))
  })
  vi.stubGlobal('fetch', fetcher)
  await expect(verifyPreviousTask(new AbortController().signal)).rejects.toThrow('记录已变化')
  expect(localStorage.getItem(submissionSlot)).toBe(other)
})
