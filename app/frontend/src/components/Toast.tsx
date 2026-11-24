import type { Toast } from '../types'

export function ToastView({ toast }: { toast: Toast }) {
  return (
    <div className={`toast ${toast.kind}`} role="status" data-testid="toast" data-kind={toast.kind}>
      <span className="toast-icon" aria-hidden>{toast.kind === 'success' ? '✓' : '!'}</span>
      {toast.text}
    </div>
  )
}
