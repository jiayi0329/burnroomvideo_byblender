import { useEffect, useState } from 'react'
import { ApiError, createApiClient, type RequestEvent } from '@/lib/api/client'
import { parseReport, type JobReport } from './report'

export function useReport(scene?: string | null, jobId?: string) {
  const key = `${scene}/${jobId}`
  const [value, setValue] = useState<{
    key?: string
    report?: JobReport
    loading: boolean
    error?: string
    trace?: RequestEvent
  }>({ loading: false })
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    if (
      !scene ||
      !jobId ||
      !/^[A-Za-z0-9_-]{1,96}$/.test(scene) ||
      !/^[A-Za-z0-9_-]{1,96}$/.test(jobId)
    )
      return
    const controller = new AbortController()
    let disposed = false,
      timer: ReturnType<typeof setTimeout> | undefined,
      trace: RequestEvent | undefined
    const api = createApiClient({
      enabled: true,
      sink: (event) => {
        trace = event
      },
    })
    async function poll() {
      try {
        const raw = await api.read(
          `/api/room-jobs/${jobId}/report?scene_code=${encodeURIComponent(scene!)}&room_id=Room8`,
          { signal: controller.signal },
        )
        const report = parseReport(raw, scene!, jobId!)
        if (disposed) return
        setValue({ key, report, loading: false, trace })
        if (['created', 'preparing', 'rendering', 'encoding'].includes(report.runtime.state))
          timer = setTimeout(() => void poll(), 3000)
      } catch (e) {
        // Failed reports revoke media approval; never keep a stale video authorization.
        if (!disposed)
          setValue({
            key,
            loading: false,
            trace,
            error: e instanceof ApiError ? e.message : '报告格式或任务归属校验失败',
          })
      }
    }
    queueMicrotask(() => {
      if (!disposed) {
        setValue({ key, loading: true })
        void poll()
      }
    })
    return () => {
      disposed = true
      controller.abort()
      clearTimeout(timer)
    }
  }, [scene, jobId, key, retry])
  return {
    ...(value.key === key ? value : { loading: Boolean(jobId) }),
    refresh: () => setRetry((n) => n + 1),
  }
}
