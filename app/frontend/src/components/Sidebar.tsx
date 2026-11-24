import type { Project } from '../types'

interface Props {
  projects: Project[]
  current: string
  counts: Record<string, number>
  onSelect: (id: string) => void
}

export function Sidebar({ projects, current, counts, onSelect }: Props) {
  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  return (
    <aside className="sidebar" aria-label="Projects">
      <div className="sidebar-title">Projects</div>
      <ul>
        {projects.map((p) => (
          <li key={p.id}>
            <button
              className={`project ${p.id === current ? 'current' : ''}`}
              data-testid={`project-${p.id}`}
              aria-current={p.id === current}
              onClick={() => onSelect(p.id)}
            >
              <span className="dot" />
              {p.name}
              {p.id === current && <span className="pill">{total}</span>}
            </button>
          </li>
        ))}
      </ul>
      <div className="sidebar-foot">Synthetic test workspace</div>
    </aside>
  )
}
