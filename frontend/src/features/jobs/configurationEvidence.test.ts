import { expect, it } from 'vitest'
import { configurationEvidence } from './configurationEvidence'
import type { JobReport } from './report'
import { createRecorder } from '@/lib/telemetry/operations'

it('配置摘要只来自报告白名单，不冒充完整引擎快照或混入草稿与日志', () => {
  const report = {
    identity: { scene_code: 'scan', room_id: 'Room8', job_id: 'job', asset_version: 'asset' },
    configuration: { configuration_sha256: 'a'.repeat(64), baseline_id: 'verified-baseline' },
    trace: { secret: 'private' }, draft: { fire: 99 }, operations: { events: ['raw-secret'] },
  } as unknown as JobReport
  const result = configurationEvidence(report)
  expect(result.identity.job_id).toBe('job')
  expect(result.configuration).toEqual(report.configuration)
  expect(result.full_engine_snapshot).toBe(false)
  expect(result.scope).toBe('report_configuration_summary_not_engine_snapshot')
  expect(JSON.stringify(result)).not.toMatch(/private|draft|raw-secret/)
})
it('成果导出复用操作日志字段，不记录文件和配置正文', () => {
  const events: unknown[] = []
  createRecorder(e => events.push(e)).record('artifact_export', () => {})
  expect(events[0]).toMatchObject({ operation: 'artifact_export', stage: 'browser', result: 'success', duration_ms: expect.any(Number), trace_id: expect.any(String) })
  expect(JSON.stringify(events)).not.toMatch(/configuration_sha256|body|parameters/)
})
