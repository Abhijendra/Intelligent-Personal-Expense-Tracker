import { CircleAlert, CircleCheck, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { ToastContext, type ShowToast, type ToastKind } from './toast'

const VISIBLE_MS = 5000
const FADE_MS = 250 // matches .flash.is-hiding in style.css

interface ToastItem {
  id: number
  message: string
  kind: ToastKind
}

function Toast({ toast, onRemove }: { toast: ToastItem; onRemove: (id: number) => void }) {
  const [hiding, setHiding] = useState(false)

  useEffect(() => {
    const timer = hiding
      ? setTimeout(() => onRemove(toast.id), FADE_MS)
      : setTimeout(() => setHiding(true), VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [hiding, onRemove, toast.id])

  return (
    <div className={`flash flash--${toast.kind}${hiding ? ' is-hiding' : ''}`} role="status">
      {toast.kind === 'error' ? <CircleAlert size={18} aria-hidden /> : <CircleCheck size={18} aria-hidden />}
      <span>{toast.message}</span>
      <button type="button" className="flash-close" aria-label="Dismiss" onClick={() => setHiding(true)}>
        <X size={16} aria-hidden />
      </button>
    </div>
  )
}

export default function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const nextId = useRef(0)

  const showToast = useCallback<ShowToast>((message, kind) => {
    const id = nextId.current++
    setToasts((current) => [...current, { id, message, kind }])
  }, [])

  const removeToast = useCallback((id: number) => {
    setToasts((current) => current.filter((t) => t.id !== id))
  }, [])

  return (
    <ToastContext value={showToast}>
      {children}
      <div className="flash-messages" aria-live="polite">
        {toasts.map((t) => (
          <Toast key={t.id} toast={t} onRemove={removeToast} />
        ))}
      </div>
    </ToastContext>
  )
}
