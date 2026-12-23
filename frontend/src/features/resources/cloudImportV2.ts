export const cloudBase = '/api/vendor-cloud/v2'
export const pendingSlot = 'burnscape.vendor-cloud.pending.v2'
export const legacySlot = 'burnscape.vendor-cloud.pending.v1'
export const terminalStates = ['completed', 'failed', 'interrupted']
export interface ImportFile {
  relative_path: string; size_bytes: number | null; sha256: string | null
  download_status: string; validation_status: string; storage_status: string
}
export interface ImportJob {
  import_id: string; scene_code: string; scene_name?: string; state: string; phase?: string | null
  created_at?: string; completed_files: number; total_files: number | null
  downloaded_bytes: number; total_download_bytes: number | null; current_file?: string | null
  files: ImportFile[]; error_code?: string | null; revision?: number
  result?: { version_id: string; manifest_sha256: string; spatial_status?: string } | null
}
export const validImportId = (value: unknown): value is string => typeof value === 'string' && /^import-[a-f0-9]{32}$/.test(value)
export function parseJob(value: unknown): ImportJob {
  const job = value as ImportJob
  if (!job || !validImportId(job.import_id) || typeof job.scene_code !== 'string' ||
      !['queued','running',...terminalStates].includes(job.state) || !Array.isArray(job.files)) throw Error('Invalid import response')
  if (job.current_file !== undefined && job.current_file !== null && typeof job.current_file !== 'string') throw Error('Invalid current file')
  if (job.state === 'running' && !['resolving','downloading','validating','persisting'].includes(job.phase ?? '')) throw Error('Invalid phase')
  for (const count of [job.completed_files, job.downloaded_bytes])
    if (!Number.isSafeInteger(count) || count < 0) throw Error('Invalid progress')
  for (const [total, count] of [[job.total_files,job.completed_files],[job.total_download_bytes,job.downloaded_bytes]])
    if (total !== null && (!Number.isSafeInteger(total) || total < (count ?? 0))) throw Error('Invalid progress total')
  for (const file of job.files) {
    if (typeof file.relative_path !== 'string' || (file.size_bytes !== null && (!Number.isSafeInteger(file.size_bytes) || file.size_bytes < 0)) ||
        !['pending','running','completed','failed'].includes(file.download_status) ||
        !['pending','passed','failed'].includes(file.validation_status) || !['pending','verified','failed'].includes(file.storage_status)) throw Error('Invalid file evidence')
  }
  return job
}
export async function keyDigest(key: string) {
  const bytes = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key))
  return [...new Uint8Array(bytes)].map(n => n.toString(16).padStart(2,'0')).join('')
}
export type Pending = { key: string; scene_code: string; import_id?: string }
export function pendingRecord(): { pending?: Pending; legacy: boolean; blocked: boolean } {
  try {
    const raw = localStorage.getItem(pendingSlot)
    const value = raw ? JSON.parse(raw) as Pending : undefined
    if (value && (typeof value.key !== 'string' || !/^[A-Za-z0-9_-]{16,96}$/.test(value.key) ||
        typeof value.scene_code !== 'string' || (value.import_id !== undefined && !validImportId(value.import_id)))) throw Error('Invalid pending record')
    return {pending:value,legacy:Boolean(localStorage.getItem(legacySlot)),blocked:false}
  } catch { return {legacy:false,blocked:true} }
}
