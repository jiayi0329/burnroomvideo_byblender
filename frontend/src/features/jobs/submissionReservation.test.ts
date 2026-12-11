import { afterEach, expect, it, vi } from 'vitest'
import { mkdtemp, rm, readFile, readdir } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve, sep } from 'node:path'
import { reserveSubmission } from '../../../local/submission-reservation'
import { readonlyProxy } from '../../../local/readonly-proxy'
import { Readable } from 'node:stream'
import { EventEmitter } from 'node:events'
import type { IncomingMessage, ServerResponse } from 'node:http'

const directories: string[] = []
afterEach(async () => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  for (const directory of directories.splice(0)) {
    const target = resolve(directory)
    if (!target.startsWith(resolve(tmpdir()) + sep + 'v15-review-test-'))
      throw Error('unsafe_test_cleanup')
    await rm(target, { recursive: true, force: true })
  }
})

it('代理拦截本轮第二个键：不请求上游，复用既有脱敏失败日志', async () => {
  const directory = await root()
  vi.spyOn(process, 'cwd').mockReturnValue(join(directory, 'frontend'))
  const fetcher = vi.fn().mockImplementation(
    async () =>
      new Response(
        JSON.stringify({
          job_id: 'fixture-job',
          scene_code: 'fixture',
          room_id: 'Room8',
        }),
        { status: 202 },
      ),
  )
  vi.stubGlobal('fetch', fetcher)
  let middleware!: (req: IncomingMessage, res: ServerResponse, next: () => void) => Promise<void>
  const plugin = readonlyProxy({
    ROOM_API_TARGET: 'http://fixture.invalid:8000',
    ROOM_V15_SUBMIT_ENABLED: '1',
    ROOM_V15_REVIEW_ID: 'c'.repeat(64),
  })
  const configure = plugin.configureServer as (server: unknown) => void
  configure({
    middlewares: {
      use(handler: unknown) {
        middleware = handler as typeof middleware
      },
    },
  })
  const body = {
    scene_code: 'fixture',
    room_id: 'Room8',
    asset_version: 'fixture-v',
    layout_version_id: 7,
    style_preset: 'v15',
    preset: 'story18',
    camera_mode: 'storyboard',
    confirm_render: true,
    baseline_id: 'room8-v15-18s-movie03',
  }
  async function post(key: string) {
    const req = Object.assign(Readable.from([Buffer.from(JSON.stringify(body))]), {
      method: 'POST',
      url: '/api/room-jobs',
      headers: { host: '127.0.0.1:5173', origin: 'http://127.0.0.1:5173', 'idempotency-key': key },
    })
    const events = new EventEmitter()
    const res = Object.assign(events, {
      statusCode: 200,
      body: '',
      setHeader() {},
      end(value: string) {
        this.body = value
        events.emit('finish')
      },
    })
    await middleware(req as unknown as IncomingMessage, res as unknown as ServerResponse, () => {})
    return res
  }
  expect((await post('fixture-key-1')).statusCode).toBe(202)
  const second = await post('fixture-key-2')
  expect(second.statusCode).toBe(409)
  expect(JSON.parse(second.body).code).toBe('v15_review_submission_blocked')
  expect(fetcher).toHaveBeenCalledOnce()
  await vi.waitFor(async () => {
    const logs = join(directory, 'data/logs/operations')
    const events = (
      await Promise.all((await readdir(logs)).map((name) => readFile(join(logs, name), 'utf8')))
    ).join('\n')
    expect(events).toContain('test_submit_failed')
    expect(events).not.toContain('fixture-key-1')
    expect(events).not.toContain('fixture-key-2')
  })
})
async function root() {
  const path = await mkdtemp(join(tmpdir(), 'v15-review-test-'))
  directories.push(path)
  return path
}
it('审核先固定一个原键和配置，允许同键核对但拒绝换键或换参数', async () => {
  const path = await root(),
    review = 'a'.repeat(64)
  await reserveSubmission(path, review, 'fixture-key-1', { preset: 'story18', room_id: 'Room8' })
  await reserveSubmission(path, review, 'fixture-key-1', { room_id: 'Room8', preset: 'story18' })
  await expect(
    reserveSubmission(path, review, 'fixture-key-2', { preset: 'story18', room_id: 'Room8' }),
  ).rejects.toThrow()
  await expect(
    reserveSubmission(path, review, 'fixture-key-1', { preset: 'test' }),
  ).rejects.toThrow()
  const saved = await readFile(join(path, review + '.json'), 'utf8')
  expect(saved).not.toContain('fixture-key-1')
  expect(JSON.parse(saved).key_sha256).toMatch(/^[a-f0-9]{64}$/)
})
it('两个并发新键只有一个能占用本轮审核，不自动释放或重新分配', async () => {
  const path = await root(),
    review = 'b'.repeat(64)
  const result = await Promise.allSettled([
    reserveSubmission(path, review, 'fixture-key-1', { preset: 'story18' }),
    reserveSubmission(path, review, 'fixture-key-2', { preset: 'story18' }),
  ])
  expect(result.filter((v) => v.status === 'fulfilled')).toHaveLength(1)
  expect(result.filter((v) => v.status === 'rejected')).toHaveLength(1)
})
