import type { ActivityItem, Project, Task } from './types'

export interface ApiError {
  status: number
  field: string
  message: string
}

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  })
  if (!res.ok) {
    let detail = { field: '', message: res.statusText }
    try {
      const j = await res.json()
      if (j && j.detail && typeof j.detail === 'object') detail = j.detail
    } catch {
      /* non-JSON error body */
    }
    const err: ApiError = { status: res.status, field: detail.field, message: detail.message }
    throw err
  }
  return (await res.json()) as T
}

export const api = {
  projects: () => call<Project[]>('GET', '/api/projects'),
  list: (project: string, q: string, status: string) =>
    call<{ tasks: Task[]; counts: Record<string, number> }>(
      'GET',
      `/api/tasks?project=${encodeURIComponent(project)}&q=${encodeURIComponent(q)}&status=${encodeURIComponent(status)}`,
    ),
  create: (project: string, payload: Record<string, unknown>) =>
    call<Task>('POST', `/api/tasks?project=${encodeURIComponent(project)}`, payload),
  update: (id: number, payload: Record<string, unknown>) => call<Task>('PATCH', `/api/tasks/${id}`, payload),
  duplicate: (id: number) => call<Task>('POST', `/api/tasks/${id}/duplicate`),
  remove: (id: number) => call<{ ok: boolean }>('DELETE', `/api/tasks/${id}`),
  undo: () => call<Task>('POST', '/api/tasks/undo'),
  bulk: (ids: number[], status: string) => call<{ updated: number[] }>('POST', '/api/tasks/bulk-status', { ids, status }),
  activity: () => call<ActivityItem[]>('GET', '/api/activity?limit=12'),
  exportCsv: async (project: string) => {
    const res = await fetch(`/api/tasks/export.csv?project=${encodeURIComponent(project)}`, { cache: 'no-store' })
    return await res.text()
  },
}

export function isApiError(e: unknown): e is ApiError {
  return typeof e === 'object' && e !== null && 'status' in e && 'message' in e
}
