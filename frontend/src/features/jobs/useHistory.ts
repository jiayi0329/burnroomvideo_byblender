import { useEffect, useState } from 'react'
import { createApiClient, ApiError } from '@/lib/api/client'
import { jobs, type Job } from '@/features/resources/contracts'

export function useHistory(scene: string | null, seed: Job[], enabled: boolean) {
  const [revision, setRevision] = useState(0), [cursor, setCursor] = useState<{ scene: string | null; page: number }>({ scene: null, page: 0 })
  const page = cursor.scene === scene ? cursor.page : 0
  const [value, setValue] = useState<{ key?: string; items: Job[]; page: number; hasMore: boolean; loading: boolean; error?: string }>({ items: [], page: -1, hasMore: false, loading: false })
  useEffect(() => {
    if (!enabled || !scene || !/^[A-Za-z0-9_-]{1,96}$/.test(scene)) return
    const controller = new AbortController()
    async function load() {
      setValue(old => ({ ...old, loading: true, error: undefined }))
      try {
        const result = await createApiClient({ enabled: true }).read<{ jobs: unknown[]; has_more: boolean }>(`/api/room-jobs?scene_code=${encodeURIComponent(scene!)}&limit=20&offset=${page * 20}`, { signal: controller.signal })
        const items = jobs(result)
        if (typeof result.has_more !== 'boolean' || items.some(j => j.scene_code !== scene)) throw Error('namespace')
        if (!controller.signal.aborted) setValue(old => ({ key: scene!, page, items: page > 0 && old.key === scene ? [...new Map([...old.items, ...items].map(j => [j.job_id, j])).values()] : items, hasMore: result.has_more, loading: false }))
      } catch (e) {
        if (!controller.signal.aborted) setValue(old => ({ ...old, key: scene!, items: old.key === scene ? old.items : [], loading: false, error: e instanceof ApiError ? e.message : '任务列表格式异常，请刷新列表。' }))
      }
    }
    void load()
    return () => controller.abort()
  }, [scene, enabled, page, revision])
  return { items: value.key === scene ? value.items : seed.filter(j => !scene || j.scene_code === scene).slice(0, 20), loading: value.loading,
    error: value.key === scene ? value.error : undefined, hasMore: value.key === scene && value.hasMore,
    refresh: () => { setCursor({ scene, page: 0 }); setRevision(v => v + 1) }, more: () => { if (!value.loading && value.hasMore) { setCursor({ scene, page: value.page + 1 }); setRevision(v => v + 1) } } }
}
