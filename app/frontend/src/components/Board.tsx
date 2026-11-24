import { FILTERS, STATUSES, STATUS_LABEL } from '../types'
import type { Filter, Status, Task } from '../types'
import { TaskCard } from './TaskCard'

interface Props {
  tasks: Task[]
  counts: Record<string, number>
  filter: Filter | null
  search: string
  onFilter: (f: Filter | null) => void
  onOpen: (t: Task) => void
  selected: number[]
  onToggle: (id: number) => void
  bulkStatus: Status
  onBulkStatus: (s: Status) => void
  onBulk: () => void
}

const FILTER_LABEL: Record<Filter, string> = { ...STATUS_LABEL, ALL: 'All' }

export function Board(p: Props) {
  return (
    <section data-testid="board" className="board-wrap">
      <div className="toolbar">
        <div className="chips" role="group" aria-label="Status filter" data-testid="status-filter"
             data-value={p.filter ?? ''}>
          {FILTERS.map((f) => (
            <button
              key={f}
              className={`chip ${p.filter === f ? 'on' : ''}`}
              data-testid={`filter-chip-${f}`}
              aria-pressed={p.filter === f}
              onClick={() => p.onFilter(f)}
            >
              {FILTER_LABEL[f]}
            </button>
          ))}
        </div>
        {p.search && (
          <span className="search-pill" data-testid="active-search" data-value={p.search}>
            Search: “{p.search}”
          </span>
        )}
        <div className={`bulkbar ${p.selected.length ? 'show' : ''}`}>
          <span data-testid="selected-count">{p.selected.length} selected</span>
          <select
            data-testid="bulk-status-select"
            aria-label="Bulk status"
            value={p.bulkStatus}
            onChange={(e) => p.onBulkStatus(e.target.value as Status)}
          >
            {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
          </select>
          <button className="btn small" data-testid="bulk-update-button" disabled={!p.selected.length} onClick={p.onBulk}>
            Apply
          </button>
        </div>
      </div>
      <div className="board">
        {STATUSES.map((s) => {
          const col = p.tasks.filter((t) => t.status === s)
          return (
            <div className="column" data-testid="column" data-status={s} key={s}>
              <div className="column-head">
                <span className={`col-dot ${s.toLowerCase()}`} />
                <h2>{STATUS_LABEL[s]}</h2>
                <span className="count" data-testid="column-count">{p.counts[s] ?? 0}</span>
              </div>
              <div className="cards">
                {col.map((t) => (
                  <TaskCard key={t.id} task={t} selected={p.selected.includes(t.id)} onOpen={p.onOpen} onToggle={p.onToggle} />
                ))}
                {col.length === 0 && <div className="empty">No tasks</div>}
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}
