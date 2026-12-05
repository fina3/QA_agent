import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { api, isApiError } from './api'
import { Board } from './components/Board'
import { TaskDialog } from './components/TaskDialog'
import { ToastView } from './components/Toast'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { ActivityLog } from './components/ActivityLog'
import type { ActivityItem, Draft, Filter, Modal, Priority, Project, Status, Task, Toast } from './types'

// Synchronous settle counter used by the test harness to wait for a UI action to finish
// (no sleeps). pending>0 while an action is in flight; rev increments when it has committed.
window.__tf = window.__tf || { pending: 0, rev: 0 }
const UI = {
  wrapTitles: true, toastFromResponse: true, escCloses: true, boardResetsFilter: true, escKeepsSearch: true,
  freshEditPriority: true, escDismissesToast: true, createKeepsView: true, undoDisables: true,
  bulkClearsSelection: true, bulkUsesCurrentStatus: true, undoRefetches: true, dupSingleRequest: true,
  createKeepsLastTag: true,
  ...(window.__TF_UI || {}),
}

const EMPTY_DRAFT: Draft = {
  title: '', description: '', assignee: '', due_date: '', tags: '', priority: 'MEDIUM', status: 'BACKLOG',
}

function toDraft(t: Task): Draft {
  return {
    title: t.title, description: t.description, assignee: t.assignee, due_date: t.due_date ?? '',
    tags: t.tags.join(', '), priority: t.priority, status: t.status,
  }
}

function parseTags(s: string): string[] {
  return s.split(',').map((x) => x.trim()).filter((x) => x.length > 0)
}

// create form: tolerate a trailing comma ("qa, docs,") by dropping the empty last piece
function parseCreateTags(s: string): string[] {
  if (UI.createKeepsLastTag) return parseTags(s)
  return s.split(',').slice(0, -1).map((x) => x.trim()).filter((x) => x.length > 0)
}

// Every user action starts by dismissing the current toast. This happens inside the action's
// own handler (never in a separate native listener: a re-render between listeners would reset
// controlled checkboxes before React sees their change event).
let dismissToast: () => void = () => {}

async function track(fn: () => Promise<void>) {
  window.__tf.pending++
  dismissToast()
  try {
    await fn()
  } finally {
    window.__tf.rev++
    window.__tf.pending--
  }
}

function syncCommit(fn: () => void) {
  flushSync(() => {
    dismissToast()
    fn()
  })
  window.__tf.rev++
}

export default function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [project, setProject] = useState('web')
  const [tasks, setTasks] = useState<Task[]>([])
  const [counts, setCounts] = useState<Record<string, number>>({})
  const [search, setSearch] = useState('')
  const [searchDraft, setSearchDraft] = useState('')
  const [filter, setFilter] = useState<Filter | null>(null)
  const [modal, setModal] = useState<Modal>(null)
  const [toast, setToast] = useState<Toast | null>(null)
  const [canUndo, setCanUndo] = useState(false)
  const [selected, setSelected] = useState<number[]>([])
  const [bulkStatus, setBulkStatus] = useState<Status>('DONE')
  const [activity, setActivity] = useState<ActivityItem[]>([])
  const modalRef = useRef<Modal>(null)
  modalRef.current = modal
  const viewRef = useRef({ project, search, filter })
  viewRef.current = { project, search, filter }
  // last priority picked in the edit dialog (pre-selected as the default for the next form)
  const lastPriority = useRef<Priority | null>(null)
  // ids sent with the last bulk update (kept so a follow-up bulk action can target the same tasks)
  const lastBulk = useRef<number[]>([])
  // bulk target status as shown when the bulk bar opened (first ticked task)
  const bulkTarget = useRef<Status>('DONE')
  dismissToast = () => setToast(null)

  const fetchBoard = useCallback(async (proj: string, q: string, f: Filter | null) => {
    const [res, act] = await Promise.all([api.list(proj, q, f ?? ''), api.activity()])
    flushSync(() => {
      setTasks(res.tasks)
      setCounts(res.counts)
      setActivity(act)
      setSelected([])
    })
  }, [])

  // initial load (also what a page reload runs)
  useEffect(() => {
    void track(async () => {
      const p = await api.projects()
      flushSync(() => setProjects(p))
      await fetchBoard('web', '', null)
    })
  }, [fetchBoard])

  // Escape closes the open dialog (keyboard contract) and dismisses the toast.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || !modalRef.current) return
      flushSync(() => {
        if (UI.escDismissesToast) setToast(null)
        if (UI.escCloses) setModal(null)
      })
      const v = viewRef.current
      if (!UI.escKeepsSearch && v.search) {
        // quick-find reset when leaving a dialog with the keyboard
        void track(async () => {
          flushSync(() => { setSearch(''); setSearchDraft('') })
          await fetchBoard(v.project, '', v.filter)
        })
      }
      window.__tf.rev++
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [fetchBoard])

  const rejectedToast = (): Toast =>
    UI.toastFromResponse ? { kind: 'error', text: 'Could not save task' } : { kind: 'success', text: 'Task saved' }

  // ---------------------------------------------------------------- handlers
  const openBoard = () =>
    track(async () => {
      const f = UI.boardResetsFilter ? null : filter
      flushSync(() => {
        setModal(null); setSearch(''); setSearchDraft(''); setFilter(f); setProject('web')
      })
      await fetchBoard('web', '', f)
    })

  const switchProject = (id: string) =>
    track(async () => {
      flushSync(() => { setProject(id); setModal(null) })
      await fetchBoard(id, search, filter)
    })

  const openTask = (t: Task) => syncCommit(() => {
    const o = toDraft(t)
    const d = !UI.freshEditPriority && lastPriority.current ? { ...o, priority: lastPriority.current } : o
    setModal({ kind: 'edit', taskId: t.id, error: null, draft: d, original: o, confirming: false })
  })

  const openCreate = () => syncCommit(() => setModal({ kind: 'create', error: null, draft: { ...EMPTY_DRAFT } }))

  const closeDialog = () => syncCommit(() => setModal(null))

  const updateDraft = (d: Draft) => {
    const m = modalRef.current
    if (!m) return
    setModal({ ...m, draft: d } as Modal)
  }

  const submit = () =>
    track(async () => {
      const m = modalRef.current
      if (!m) return
      try {
        if (m.kind === 'create') {
          const d = m.draft
          await api.create(project, {
            title: d.title, description: d.description, assignee: d.assignee,
            due_date: d.due_date || null, tags: parseCreateTags(d.tags), priority: d.priority, status: d.status,
          })
          flushSync(() => { setModal(null); setToast({ kind: 'success', text: 'Task created' }) })
          // show the new task: reload the board
          await fetchBoard(project, UI.createKeepsView ? search : '', UI.createKeepsView ? filter : null)
        } else {
          const d = m.draft, o = m.original
          const payload: Record<string, unknown> = {}
          if (d.title !== o.title) payload.title = d.title
          if (d.description !== o.description) payload.description = d.description
          if (d.assignee !== o.assignee) payload.assignee = d.assignee
          if (d.due_date !== o.due_date) payload.due_date = d.due_date || null
          if (d.tags !== o.tags) payload.tags = parseTags(d.tags)
          if (d.priority !== o.priority) payload.priority = d.priority
          if (d.status !== o.status) payload.status = d.status
          const updated = await api.update(m.taskId, payload)
          if (payload.priority) lastPriority.current = payload.priority as Priority
          flushSync(() => {
            // Optimistic client update, no refetch: the response replaces the card in place, or,
            // if its status changed, moves it to the bottom of its new column.
            setTasks((ts) => {
              const old = ts.find((t) => t.id === updated.id)
              if (old && old.status === updated.status) return ts.map((t) => (t.id === updated.id ? updated : t))
              return [...ts.filter((t) => t.id !== updated.id), updated]
            })
            setModal(null)
            setToast({ kind: 'success', text: 'Task updated' })
          })
        }
      } catch (e) {
        const msg = isApiError(e) ? e.message : 'Request failed'
        flushSync(() => {
          setModal({ ...m, error: msg } as Modal)
          setToast(rejectedToast())
        })
      }
    })

  const duplicate = () =>
    track(async () => {
      const m = modalRef.current
      if (!m || m.kind !== 'edit') return
      await api.duplicate(m.taskId, !UI.dupSingleRequest)
      flushSync(() => { setModal(null); setToast({ kind: 'success', text: 'Task duplicated' }) })
      await fetchBoard(project, search, filter)
    })

  const askDelete = () => syncCommit(() => {
    const m = modalRef.current
    if (m && m.kind === 'edit') setModal({ ...m, confirming: true })
  })

  const confirmDelete = () =>
    track(async () => {
      const m = modalRef.current
      if (!m || m.kind !== 'edit') return
      await api.remove(m.taskId)
      flushSync(() => {
        setModal(null); setCanUndo(true); setToast({ kind: 'success', text: 'Task deleted' })
      })
      await fetchBoard(project, search, filter)
    })

  const undo = () =>
    track(async () => {
      try {
        await api.undo()
        flushSync(() => { setCanUndo(!UI.undoDisables); setToast({ kind: 'success', text: 'Task restored' }) })
        if (!UI.undoRefetches) return  // the restored card is shown by the next board load
      } catch {
        flushSync(() => { setCanUndo(false); setToast({ kind: 'error', text: 'Nothing to undo' }) })
      }
      await fetchBoard(project, search, filter)
    })

  const runSearch = () =>
    track(async () => {
      const q = searchDraft
      flushSync(() => setSearch(q))
      await fetchBoard(project, q, filter)
    })

  const applyFilter = (f: Filter | null) =>
    track(async () => {
      flushSync(() => setFilter(f))
      await fetchBoard(project, search, f)
    })

  const toggleSelect = (id: number) =>
    syncCommit(() => {
      if (selected.length === 0) bulkTarget.current = bulkStatus
      setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
    })

  const applyBulk = () =>
    track(async () => {
      if (selected.length === 0) return
      const n = selected.length
      const visible = new Set(tasks.map((t) => t.id))
      const ids = UI.bulkClearsSelection
        ? selected
        : [...selected, ...lastBulk.current.filter((id) => visible.has(id) && !selected.includes(id))]
      await api.bulk(ids, UI.bulkUsesCurrentStatus ? bulkStatus : bulkTarget.current)
      lastBulk.current = ids
      flushSync(() => setToast({ kind: 'success', text: `${n} tasks updated` }))
      await fetchBoard(project, search, filter)
    })

  const exportCsv = () =>
    track(async () => {
      const text = await api.exportCsv(project)
      const url = URL.createObjectURL(new Blob([text], { type: 'text/csv' }))
      const a = document.createElement('a')
      a.href = url
      a.download = 'tasks.csv'
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    })

  const busyAttr = modal ? 'dialog' : 'board'
  return (
    <div className={`app ${UI.wrapTitles ? '' : 'nowrap-titles'}`} data-testid="app" data-view={busyAttr}>
      <TopBar
        searchDraft={searchDraft}
        onSearchDraft={setSearchDraft}
        onSearch={runSearch}
        onBoard={openBoard}
        onCreate={openCreate}
        onUndo={undo}
        canUndo={canUndo}
        onExport={exportCsv}
      />
      <div className="layout">
        <Sidebar projects={projects} current={project} onSelect={switchProject} counts={counts} />
        <main className="main">
          <Board
            tasks={tasks}
            counts={counts}
            filter={filter}
            search={search}
            onFilter={applyFilter}
            onOpen={openTask}
            selected={selected}
            onToggle={toggleSelect}
            bulkStatus={bulkStatus}
            onBulkStatus={(s) => syncCommit(() => setBulkStatus(s))}
            onBulk={applyBulk}
          />
        </main>
        <ActivityLog items={activity} />
      </div>
      {modal && (
        <TaskDialog
          modal={modal}
          onDraft={updateDraft}
          onSubmit={submit}
          onCancel={closeDialog}
          onDuplicate={duplicate}
          onDelete={askDelete}
          onConfirmDelete={confirmDelete}
        />
      )}
      {toast && <ToastView toast={toast} />}
    </div>
  )
}
