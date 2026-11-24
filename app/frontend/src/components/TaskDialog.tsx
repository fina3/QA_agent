import { useEffect, useRef } from 'react'
import { PRIORITIES, STATUSES, STATUS_LABEL } from '../types'
import type { Draft, Modal, Priority, Status } from '../types'

interface Props {
  modal: Exclude<Modal, null>
  onDraft: (d: Draft) => void
  onSubmit: () => void
  onCancel: () => void
  onDuplicate: () => void
  onDelete: () => void
  onConfirmDelete: () => void
}

export function TaskDialog({ modal, onDraft, onSubmit, onCancel, onDuplicate, onDelete, onConfirmDelete }: Props) {
  const d = modal.draft
  const titleRef = useRef<HTMLInputElement>(null)
  useEffect(() => { titleRef.current?.focus() }, [])
  const set = (k: keyof Draft, v: string) => onDraft({ ...d, [k]: v })
  const isEdit = modal.kind === 'edit'
  return (
    <div className="overlay">
      <div
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dlg-title"
        data-testid="task-edit-dialog"
        data-kind={modal.kind}
        data-task-id={isEdit ? modal.taskId : ''}
      >
        <h3 id="dlg-title">{isEdit ? `Edit TF-${modal.taskId}` : 'New task'}</h3>
        <form onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
          <label>Title
            <input ref={titleRef} data-testid="task-title-input" value={d.title} onChange={(e) => set('title', e.target.value)} />
          </label>
          {modal.error && <div className="form-error" role="alert" data-testid="form-error">{modal.error}</div>}
          <label>Description
            <textarea data-testid="task-desc-input" rows={2} value={d.description} onChange={(e) => set('description', e.target.value)} />
          </label>
          <div className="row">
            <label>Assignee
              <input data-testid="task-assignee-input" value={d.assignee} onChange={(e) => set('assignee', e.target.value)} />
            </label>
            <label>Due date
              <input type="date" data-testid="task-due-input" value={d.due_date} onChange={(e) => set('due_date', e.target.value)} />
            </label>
          </div>
          <div className="row">
            <label>Priority
              <select data-testid="task-priority-select" value={d.priority} onChange={(e) => set('priority', e.target.value as Priority)}>
                {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </label>
            <label>Status
              <select data-testid="task-status-select" value={d.status} onChange={(e) => set('status', e.target.value as Status)}>
                {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
              </select>
            </label>
          </div>
          <label>Tags <span className="hint">comma separated</span>
            <input data-testid="task-tags-input" value={d.tags} onChange={(e) => set('tags', e.target.value)} />
          </label>
          <div className="dialog-actions">
            {isEdit && (
              <>
                <button type="button" className="btn ghost" data-testid="duplicate-button" onClick={onDuplicate}>Duplicate</button>
                <button type="button" className="btn danger-ghost" data-testid="delete-button" onClick={onDelete}>Delete</button>
              </>
            )}
            <span className="spacer" />
            <button type="button" className="btn ghost" data-testid="cancel-button" onClick={onCancel}>Cancel</button>
            <button type="submit" className="btn primary" data-testid="submit-task-button">{isEdit ? 'Save' : 'Create task'}</button>
          </div>
        </form>
        {isEdit && modal.confirming && (
          <div className="confirm" role="alertdialog" aria-label="Confirm delete" data-testid="delete-confirm">
            <p>Delete TF-{modal.taskId}? You can undo this from the top bar.</p>
            <button type="button" className="btn danger" data-testid="delete-confirm-button" onClick={onConfirmDelete}>Delete task</button>
          </div>
        )}
      </div>
    </div>
  )
}
