import { restoreSubmission, submissionSlot } from './submission'

/** Read-only export for a human audit, never a submission or a new key. */
export async function pendingDiagnostic() {
  const base = {
    schema_version: 1,
    scope: 'room8_pending_submission_readonly',
    browser_origin: window.location.origin,
    creates_or_retries_task: false,
    changes_storage: false,
  }
  let raw: string | null
  try {
    raw = window.localStorage.getItem(submissionSlot)
  } catch {
    return { ...base, record_state: 'storage_unavailable', key_sha256: null, payload: null }
  }
  const pending = restoreSubmission()
  if (!pending)
    return {
      ...base,
      record_state: raw === null ? 'missing' : 'invalid_format',
      key_sha256: null,
      payload: null,
    }
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pending.key))
  const keySha = Array.from(new Uint8Array(bytes), (v) => v.toString(16).padStart(2, '0')).join('')
  return {
    ...base,
    record_state: 'valid',
    key_sha256: keySha,
    payload: pending.payload,
    job_id: pending.job_id ?? null,
    submission_trace_id: pending.submission_trace_id ?? null,
    request_id: pending.request_id ?? null,
    trace_id: pending.trace_id ?? null,
  }
}
