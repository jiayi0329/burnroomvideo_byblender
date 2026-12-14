export interface ModelAsset {
  asset_id: string
  kind: 'scan_zip' | 'preview_glb'
  filename: string
  size_bytes: number
  sha256: string
  status: string
  validation: string
  summary?: { obj_path?: string; mtl_path?: string; vertices?: number; faces?: number }
  error_code?: string
  last_trace_id?: string
  last_request_id?: string
}
export interface AssetOptions {
  upload_enabled: boolean
  delete_enabled: boolean
  max_zip_bytes: number
  max_glb_bytes: number
}
export class AssetRequestError extends Error {
  code: string
  traceId?: string
  requestId?: string
  status?: number
  constructor(code: string, traceId?: string, requestId?: string, status?: number) {
    super(code)
    this.code = code
    this.traceId = traceId
    this.requestId = requestId
    this.status = status
  }
}
export const assetMessages: Record<string, string> = {
  asset_api_not_deployed: '上传资产接口尚未部署，现有Room8查询和任务接口不受影响。',
  asset_pending_upload_must_be_checked:
    '浏览器保留了另一次上传记录，请先刷新核对并处理原资产，不能更换文件后直接重发。',
  asset_service_not_configured: '资产服务尚未连接或部署。',
  asset_write_not_enabled: '本机资产写入开关尚未启用。',
  asset_upload_disabled: '服务端尚未启用上传。',
  asset_delete_disabled: '服务端尚未启用删除。',
  asset_validation_failed: '文件校验未通过，请检查ZIP中的OBJ、MTL、纹理、点位或GLB内部资源。',
  asset_uploaded_bytes_mismatch: '上传字节SHA或大小不匹配，文件未进入可用状态。',
  asset_upload_already_attempted: '该资产已尝试上传，请查询原ID，不要自动重复发送。',
  asset_connection_failed_check_original_id: '连接中断，请刷新查询原资产ID，不要重复上传。',
}
export async function assetRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    signal: init.signal ?? AbortSignal.timeout(init.method === 'PUT' ? 300000 : 15000),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok)
    throw new AssetRequestError(
      response.status === 404 && ['/api/model-assets', '/api/model-assets/options'].includes(path)
        ? 'asset_api_not_deployed'
        : (data.detail?.code ?? 'asset_request_failed'),
      response.headers.get('x-trace-id') ?? undefined,
      response.headers.get('x-request-id') ?? undefined,
      response.status,
    )
  return data as T
}
export function assetUrl(id: string, name?: string) {
  if (!/^asset-[a-f0-9]{32}$/.test(id)) throw Error('资产编号无效')
  if (name && (name.includes('\\') || name.split('/').some((p) => !p || p === '..' || p === '.')))
    throw Error('资产文件路径无效')
  return `/api/model-assets/${id}/${name ? `files/${name.split('/').map(encodeURIComponent).join('/')}` : 'content'}`
}
export const modelStatus: Record<string, string> = {
  awaiting_upload: '待上传',
  uploading: '上传中',
  validating: '待校验',
  validation_failed: '校验失败',
  awaiting_spatial_configuration: '待空间配置',
  preview_only: '仅供预览',
  deleted: '已移除',
}
export function modelAsset(value: unknown): ModelAsset {
  if (!value || typeof value !== 'object') throw Error('资产记录格式无效')
  const a = value as ModelAsset
  if (
    !/^asset-[a-f0-9]{32}$/.test(a.asset_id) ||
    !['scan_zip', 'preview_glb'].includes(a.kind) ||
    typeof a.filename !== 'string' ||
    a.filename.length > 160 ||
    !/^[a-f0-9]{64}$/.test(a.sha256) ||
    !Number.isInteger(a.size_bytes) ||
    a.size_bytes <= 0 ||
    !Object.hasOwn(modelStatus, a.status)
  )
    throw Error('资产记录格式无效')
  if (a.summary?.obj_path) assetUrl(a.asset_id, a.summary.obj_path)
  if (a.summary?.mtl_path) assetUrl(a.asset_id, a.summary.mtl_path)
  return a
}

const uploadSlot = 'burnscape.model-upload.v1'
export interface UploadPayload {
  filename: string
  kind: 'scan_zip' | 'preview_glb'
  size_bytes: number
  sha256: string
}
export async function uploadReservation(payload: UploadPayload) {
  const raw = window.localStorage.getItem(uploadSlot)
  if (raw) {
    const saved = JSON.parse(raw) as { key: string; asset_id: string; payload: UploadPayload }
    if (
      !/^[A-Za-z0-9_-]{16,96}$/.test(saved.key) ||
      !/^asset-[a-f0-9]{32}$/.test(saved.asset_id) ||
      JSON.stringify(saved.payload) !== JSON.stringify(payload)
    )
      throw new AssetRequestError('asset_pending_upload_must_be_checked')
    return saved
  }
  const key = crypto.randomUUID()
  const digest = Array.from(
    new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key))),
    (v) => v.toString(16).padStart(2, '0'),
  ).join('')
  const saved = { key, asset_id: 'asset-' + digest.slice(0, 32), payload }
  window.localStorage.setItem(uploadSlot, JSON.stringify(saved))
  return saved
}
export function clearUploadReservation(id: string) {
  const raw = window.localStorage.getItem(uploadSlot)
  if (raw && JSON.parse(raw).asset_id === id) window.localStorage.removeItem(uploadSlot)
}
