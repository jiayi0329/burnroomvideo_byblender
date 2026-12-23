import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { assetRequest, assetUrl, AssetRequestError } from './modelAssets'
import { recorder } from '@/lib/telemetry/operations'

export function ProcessingTarget({ importId, version, configured }: { importId: string; version: string; configured: boolean }) {
  const [target, setTarget] = useState<{ state: string; asset_id: string | null }>()
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    if (!configured) return
    const controller = new AbortController()
    async function load() {
      setTarget(undefined); setError('')
      try {
        if (!/^import-[a-f0-9]{32}$/.test(importId) || !/^scan-[a-f0-9]{32}$/.test(version)) throw Error('invalid')
        const data = await assetRequest<{ import_id: string; version_id?: string; state: string; asset_id: string | null; creates_asset: boolean; render_enabled: boolean }>(`/api/vendor-cloud/v2/imports/${importId}/processing-target`, { signal: controller.signal })
        if (data.import_id !== importId || (data.state !== 'import_not_completed' && data.version_id !== version) ||
          data.creates_asset !== false || data.render_enabled !== false ||
          !['ready', 'registration_required', 'asset_not_ready', 'import_not_completed'].includes(data.state)) throw Error('mismatch')
        if (data.state === 'ready') assetUrl(data.asset_id ?? '')
        else if (data.asset_id !== null) throw Error('invalid')
        if (!controller.signal.aborted) setTarget(data)
      } catch (e) {
        if (!controller.signal.aborted) setError(e instanceof AssetRequestError ? `处理资产查询暂不可用（${e.code}）；追踪：${e.traceId ?? '未提供'}` : '导入版本或绑定结果不一致，已停止。')
      }
    }
    void load()
    return () => controller.abort()
  }, [configured, importId, version, revision])
  return <section aria-label="导入资产绑定">
    <button disabled={!configured} onClick={() => recorder.record('resource_refresh', () => setRevision(v => v + 1))}>核对处理资产</button>
    {!configured ? <p>请先连接资产服务。</p> : error ? <p role="alert">{error}</p> : !target ? <p role="status">正在核对导入版本与处理资产…</p>
      : target.state === 'ready' ? <><p>已找到同一导入版本的独立处理资产。</p><Link to={`/workbench?asset=${target.asset_id}`} onClick={() => recorder.record('navigate')}>打开该资产的空间配置</Link></>
        : <p role="status">{target.state === 'registration_required' ? '扫描文件已导入，但尚未登记为房间处理资产。需要受控登记适配，当前查询不会复制文件或创建资产。'
          : target.state === 'import_not_completed' ? '导入任务尚未完成，不能进入房间处理。' : '绑定资产尚未通过校验，不能进入房间处理。'}</p>}
  </section>
}
