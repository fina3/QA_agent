interface Props {
  searchDraft: string
  onSearchDraft: (s: string) => void
  onSearch: () => void
  onBoard: () => void
  onCreate: () => void
  onUndo: () => void
  canUndo: boolean
  onExport: () => void
}

export function TopBar(p: Props) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="logo" aria-hidden>TF</span>
        <span className="brand-name">TaskFlow</span>
      </div>
      <nav className="nav">
        <button className="nav-link active" data-testid="nav-board" onClick={p.onBoard}>Board</button>
      </nav>
      <form
        className="search"
        role="search"
        onSubmit={(e) => { e.preventDefault(); p.onSearch() }}
      >
        <input
          data-testid="search-input"
          aria-label="Search tasks"
          placeholder="Search tasks…"
          value={p.searchDraft}
          onChange={(e) => p.onSearchDraft(e.target.value)}
        />
        <button type="submit" data-testid="search-button" className="btn ghost">Search</button>
      </form>
      <div className="top-actions">
        <button className="btn ghost" data-testid="undo-button" disabled={!p.canUndo} onClick={p.onUndo}>
          ↶ Undo delete
        </button>
        <button className="btn ghost" data-testid="export-button" onClick={p.onExport}>Export CSV</button>
        <button className="btn primary" data-testid="create-task-button" onClick={p.onCreate}>+ New task</button>
      </div>
    </header>
  )
}
