import type { Task } from '../types'

interface Props {
  task: Task
  selected: boolean
  onOpen: (t: Task) => void
  onToggle: (id: number) => void
}

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).map((p) => p[0]).slice(0, 2).join('').toUpperCase()
}

export function TaskCard({ task, selected, onOpen, onToggle }: Props) {
  return (
    <article
      className={`card prio-${task.priority.toLowerCase()} ${selected ? 'selected' : ''}`}
      data-testid="task-card"
      data-task-id={task.id}
    >
      <div className="card-top">
        <input
          type="checkbox"
          data-testid="task-select"
          aria-label={`Select TF-${task.id}`}
          checked={selected}
          onChange={() => onToggle(task.id)}
        />
        <span className="card-id">TF-{task.id}</span>
        <span className={`prio prio-${task.priority.toLowerCase()}`} data-testid="task-priority">{task.priority}</span>
      </div>
      <button className="card-title" data-testid="task-open" onClick={() => onOpen(task)}>
        <span data-testid="task-title">{task.title}</span>
      </button>
      <div className="tags">
        {task.tags.map((t) => (
          <span className="tag" data-testid="task-tag" key={t}>{t}</span>
        ))}
      </div>
      <div className="card-foot">
        <span className="assignee" data-testid="task-assignee" data-value={task.assignee}>
          {task.assignee && <span className="avatar" aria-hidden>{initials(task.assignee)}</span>}
          <span className="assignee-name">{task.assignee}</span>
        </span>
        <span className="due" data-testid="task-due" data-value={task.due_date ?? ''}>
          {task.due_date ? `Due ${task.due_date}` : ''}
        </span>
      </div>
    </article>
  )
}
