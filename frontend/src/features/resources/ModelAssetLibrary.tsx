import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { RoomPreview } from '@/features/room-preview/RoomPreview'
import { useResources } from './context'
import { Link } from 'react-router-dom'
import {
  assetRequest,
  uploadReservation,
  clearUploadReservation,
  assetUrl,
  assetMessages,
  modelStatus,
  modelAsset,
  AssetRequestError,
  type ModelAsset,
  type AssetOptions,
  type UploadPayload,
} from './modelAssets'
const ScanObjPreview = lazy(() => import('./ScanObjPreview'))

export function ModelAssetLibrary() {
  const [assets, setAssets] = useState<ModelAsset[]>([]),
    [options, setOptions] = useState<AssetOptions>(),
    [selected, setSelected] = useState<string>(),
    [file, setFile] = useState<File>(),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState(''),
    [error, setError] = useState<AssetRequestError>(),
    [deleting, setDeleting] = useState(false)
  const configured = useResources().modelAssetsConfigured === true
  const [incompleteAssets, setIncompleteAssets] = useState<string[]>([])
  const [readState, setReadState] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const lock = useRef(false),
    lastAsset = useRef<string | undefined>(undefined)
  const current = assets.find((a) => a.asset_id === selected)
  async function refresh(clearError = true) {
    if (clearError) setError(undefined)
    setReadState('loading')
    try {
      const [o, list] = await Promise.all([
        assetRequest<AssetOptions>('/api/model-assets/options'),
        assetRequest<{ assets: ModelAsset[]; incomplete_asset_ids?: string[] }>(
          '/api/model-assets',
        ),
      ])
      setOptions(o)
      setAssets(list.assets.map(modelAsset))
      setReadState('ready')
      setIncompleteAssets(
        (list.incomplete_asset_ids ?? []).filter((id) => /^asset-[a-f0-9]{32}$/.test(id)),
      )
    } catch (e) {
      setReadState('error')
      setError(
        e instanceof AssetRequestError
          ? e
          : new AssetRequestError('asset_connection_failed_check_original_id'),
      )
    }
  }
  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (active && configured) void refresh()
    })
    return () => {
      active = false
    }
  }, [configured])
  async function upload() {
    if (!file || lock.current || readState !== 'ready' || !options?.upload_enabled) return
    const kind = file.name.toLowerCase().endsWith('.glb')
      ? 'preview_glb'
      : file.name.toLowerCase().endsWith('.zip')
        ? 'scan_zip'
        : undefined
    if (
      !kind ||
      file.size > (kind === 'scan_zip' ? options.max_zip_bytes : options.max_glb_bytes)
    ) {
      setMessage('请选择大小在限制内的扫描ZIP或GLB文件。')
      return
    }
    lock.current = true
    setBusy(true)
    setError(undefined)
    setMessage('正在计算文件SHA，随后上传并校验…')
    try {
      const digest = Array.from(
        new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer())),
        (v) => v.toString(16).padStart(2, '0'),
      ).join('')
      const payload: UploadPayload = {
        filename: file.name,
        kind,
        size_bytes: file.size,
        sha256: digest,
      }
      const reservation = await uploadReservation(payload)
      lastAsset.current = reservation.asset_id
      const record = await assetRequest<ModelAsset>('/api/model-assets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': reservation.key },
        body: JSON.stringify(payload),
      })
      lastAsset.current = record.asset_id
      setSelected(record.asset_id)
      if (record.asset_id !== reservation.asset_id)
        throw new AssetRequestError('asset_reservation_response_invalid')
      if (record.status !== 'awaiting_upload') {
        setMessage('已找到原上传记录，请查看原状态；没有再次传输文件。')
        if (
          [
            'preview_only',
            'awaiting_spatial_configuration',
            'validation_failed',
            'deleted',
          ].includes(record.status)
        )
          clearUploadReservation(record.asset_id)
        return
      }
      await assetRequest<ModelAsset>(assetUrl(record.asset_id), {
        method: 'PUT',
        headers: { 'Content-Type': kind === 'scan_zip' ? 'application/zip' : 'model/gltf-binary' },
        body: file,
      })
      setFile(undefined)
      clearUploadReservation(record.asset_id)
      setMessage('文件已校验并登记。ZIP等待独立空间配置；GLB仅供预览，不可裁切或渲染。')
    } catch (e) {
      setError(
        e instanceof AssetRequestError
          ? e
          : new AssetRequestError('asset_connection_failed_check_original_id'),
      )
      setMessage(
        `请刷新查询原资产${lastAsset.current ? ` ${lastAsset.current}` : ''}，本页面不会自动重传。`,
      )
    } finally {
      lock.current = false
      setBusy(false)
      void refresh(false)
    }
  }
  async function remove() {
    if (!current || lock.current || readState !== 'ready' || !options?.delete_enabled || !deleting) return
    lock.current = true
    setBusy(true)
    try {
      await assetRequest(`/api/model-assets/${current.asset_id}`, {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ confirm_delete: true }),
      })
      clearUploadReservation(current.asset_id)
      setSelected(undefined)
      setDeleting(false)
      setMessage('已移除登记并停止预览；原文件保留，未影响Room8及历史资产。')
      await refresh()
    } catch (e) {
      setError(
        e instanceof AssetRequestError
          ? e
          : new AssetRequestError('asset_connection_failed_check_original_id'),
      )
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  return (
    <section className="panel model-assets" id="model-import">
      <div className="panel-heading">
        <h2>导入模型与资产管理</h2>
        <Button variant="outline" disabled={busy || !configured} onClick={() => void refresh()}>
          刷新上传资产
        </Button>
      </div>
      <div className="parameter-body">
        {incompleteAssets.length > 0 && (
          <p role="alert">
            发现未完成的资产登记，请按编号核对；本页不会自动补写：{incompleteAssets.join('，')}
          </p>
        )}
        <div className="asset-format-grid">
          <div><strong>扫描ZIP · 正式处理输入</strong><p>包含OBJ、MTL、纹理和points.json。校验后独立配置空间，再生成房间模型。</p></div>
          <div><strong>GLB · 仅供预览</strong><p>可用于资产预览和基础管理，不开放裁切和火灾渲染。</p></div>
        </div>
        <p className="tiny muted">
          上传文件和SHA独立保存，暂不加入已核验的房间来源；不会改写Room8或历史成果。
        </p>
        <label className="field upload-file-field">
          选择扫描ZIP或GLB
          <input
            type="file"
            accept=".zip,.glb"
            disabled={busy || readState !== 'ready' || !options?.upload_enabled}
            aria-describedby="asset-upload-status"
            onChange={(e) => {
              setFile(e.target.files?.[0])
              setMessage('')
            }}
          />
        </label>
        {file && <p className="file-selection">已选择：{file.name} · {(file.size / 1024 / 1024).toFixed(2)} MiB</p>}
        <Button aria-describedby="asset-upload-status" disabled={busy || readState !== 'ready' || !file || !options?.upload_enabled} onClick={() => void upload()}>
          {busy ? '正在执行资产操作…' : '上传并校验模型'}
        </Button>
        <p id="asset-upload-status" className="action-explanation" role="status">
          {!configured ? '资产服务尚未连接。请先检查页面顶部连接状态。'
            : readState === 'error' ? '资产能力读取失败。请刷新上传资产，具体原因见下方错误。'
              : readState === 'loading' || readState === 'idle' ? '正在读取资产接口与操作权限…'
                : !options?.upload_enabled ? '资产接口已连接；当前上传窗口关闭，仅可查询已有资产。'
                  : !file ? '下一步：选择扫描ZIP或GLB文件，再上传并校验。'
                    : '文件已选择，可上传并校验；成功后将生成独立资产编号。'}
        </p>
        {readState === 'ready' && assets.length === 0 && <p className="empty-state">尚无上传资产。历史Room8位于上方已登记房间列表，不属于新上传资产。</p>}
        {message && <p role="status">{message}</p>}
        {error && (
          <p role="alert">
            {assetMessages[error.code] ?? '资产操作失败，请保留原ID后重新查询。'}{' '}
            {error.traceId && <code>trace_id：{error.traceId}</code>}{' '}
            {error.requestId && <code>request_id：{error.requestId}</code>}
          </p>
        )}
        {assets.map((a) => (
          <button
            className="source-row"
            key={a.asset_id}
            onClick={() => {
              setSelected(a.asset_id)
              setDeleting(false)
            }}
          >
            <strong>{a.filename}</strong>
            <span>{a.kind === 'preview_glb' ? 'GLB资产 · 仅供预览' : '扫描资产'}</span>
            <span>{modelStatus[a.status] ?? '状态待核对'}</span>
            <code>{a.asset_id}</code>
          </button>
        ))}
        {current && (
          <>
            {current.kind === 'scan_zip' && current.status === 'awaiting_spatial_configuration' && (
              <Button asChild variant="outline">
                <Link to={`/processing?asset=${current.asset_id}`}>进入该扫描资产空间配置</Link>
              </Button>
            )}
            <dl className="data-list">
              <div>
                <dt>SHA256</dt>
                <dd>
                  <code>{current.sha256}</code>
                </dd>
              </div>
              <div>
                <dt>大小</dt>
                <dd>
                  {current.size_bytes.toLocaleString()} 字节（
                  {(current.size_bytes / 1024 ** 2).toFixed(2)} MiB）
                </dd>
              </div>
              <div>
                <dt>上传／校验状态</dt>
                <dd>
                  {modelStatus[current.status] ?? current.status} ·{' '}
                  {(
                    { passed: '校验已通过', failed: '校验失败', not_started: '尚未校验' } as Record<
                      string,
                      string
                    >
                  )[current.validation] ?? '校验状态待核对'}
                </dd>
              </div>
            </dl>
            {current.last_trace_id && (
              <p className="tiny muted">
                资产操作追踪：<code>{current.last_trace_id}</code>{' '}
                {current.last_request_id && <code>{current.last_request_id}</code>}
              </p>
            )}
            {current.error_code && (
              <p role="alert">
                {assetMessages[current.error_code] ?? '文件校验未通过，请检查输入文件。'}{' '}
                <code>{current.error_code}</code>
              </p>
            )}
            {['preview_only', 'awaiting_spatial_configuration'].includes(current.status) && (
              <Button asChild variant="outline">
                <a href={assetUrl(current.asset_id)} download={current.filename}>
                  下载上传原文件
                </a>
              </Button>
            )}
            {current.status === 'preview_only' && (
              <RoomPreview
                key={current.asset_id}
                modelUrl={assetUrl(current.asset_id)}
                correctScanTransmission={false}
                modelOnly
                failureHint="请检查上传资产状态及服务连接后重新获取。"
              />
            )}
            {current.status === 'awaiting_spatial_configuration' &&
              current.summary?.obj_path &&
              current.summary.mtl_path && (
                <Suspense fallback={<p>加载扫描预览组件…</p>}>
                  <ScanObjPreview
                    key={current.asset_id}
                    objUrl={assetUrl(current.asset_id, current.summary.obj_path)}
                    mtlUrl={assetUrl(current.asset_id, current.summary.mtl_path)}
                  />
                </Suspense>
              )}
            <p>新资产尚未配置真实空间边界、坐标系和起火点；不会套用Room8的11顶点或22号点。</p>
            <label className="confirmation">
              <input
                type="checkbox"
                checked={deleting}
                disabled={busy || readState !== 'ready' || !options?.delete_enabled}
                onChange={(e) => setDeleting(e.target.checked)}
              />
              确认移除该上传资产登记，停止其预览（原文件暂保留）
            </label>
            <Button
              variant="outline"
              disabled={busy || readState !== 'ready' || !options?.delete_enabled || !deleting}
              onClick={() => void remove()}
            >
              移除上传资产
            </Button>
          </>
        )}
      </div>
    </section>
  )
}
