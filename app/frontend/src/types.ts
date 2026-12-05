export const STATUSES = ['BACKLOG', 'IN_PROGRESS', 'BLOCKED', 'DONE'] as const
export type Status = (typeof STATUSES)[number]
export const PRIORITIES = ['LOW', 'MEDIUM', 'HIGH'] as const
export type Priority = (typeof PRIORITIES)[number]
export const FILTERS = ['BACKLOG', 'IN_PROGRESS', 'BLOCKED', 'DONE', 'ALL'] as const
export type Filter = (typeof FILTERS)[number]

export const STATUS_LABEL: Record<Status, string> = {
  BACKLOG: 'Backlog',
  IN_PROGRESS: 'In Progress',
  BLOCKED: 'Blocked',
  DONE: 'Done',
}

export interface Task {
  id: number
  project_id: string
  title: string
  description: string
  status: Status
  priority: Priority
  assignee: string
  due_date: string | null
  tags: string[]
}

export interface Project {
  id: string
  name: string
}

export interface ActivityItem {
  id: number
  task_id: number
  action: string
  at: string
}

export interface Draft {
  title: string
  description: string
  assignee: string
  due_date: string
  tags: string
  priority: Priority
  status: Status
}

export type Modal =
  | null
  | { kind: 'create'; error: string | null; draft: Draft }
  | { kind: 'edit'; taskId: number; error: string | null; draft: Draft; original: Draft; confirming: boolean }

export interface Toast {
  kind: 'success' | 'error'
  text: string
}

declare global {
  interface Window {
    __TF_UI?: {
      wrapTitles: boolean; toastFromResponse: boolean; escCloses: boolean
      boardResetsFilter?: boolean; escKeepsSearch?: boolean
      freshEditPriority?: boolean; escDismissesToast?: boolean
      createKeepsView?: boolean; undoDisables?: boolean; bulkClearsSelection?: boolean
      bulkUsesCurrentStatus?: boolean; undoRefetches?: boolean; dupSingleRequest?: boolean
      createKeepsLastTag?: boolean
    }
    __tf: { pending: number; rev: number }
  }
}
