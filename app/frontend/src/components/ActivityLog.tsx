import type { ActivityItem } from '../types'

const VERB: Record<string, string> = {
  create: 'created', update: 'updated', duplicate: 'duplicated', delete: 'deleted',
  undo: 'restored', bulk_status: 'bulk-updated',
}

export function ActivityLog({ items }: { items: ActivityItem[] }) {
  return (
    <aside className="activity" aria-label="Activity log" data-testid="activity-log">
      <div className="sidebar-title">Activity</div>
      {items.length === 0 && <div className="muted">No activity yet</div>}
      <ol>
        {items.map((a) => (
          <li key={a.id}>
            <span className="act-verb">TF-{a.task_id} {VERB[a.action] ?? a.action}</span>
            <time>{a.at.slice(11, 16)}</time>
          </li>
        ))}
      </ol>
    </aside>
  )
}
