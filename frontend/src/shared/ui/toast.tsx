import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from 'react'
import { cn } from '@/shared/lib/cn'

interface ToastItem {
  id: number
  message: string
  tone: 'default' | 'success' | 'error'
}

interface ToastContextValue {
  showToast: (message: string, tone?: ToastItem['tone']) => void
}

const ToastContext = createContext<ToastContextValue>({
  showToast: () => undefined,
})

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const showToast = useCallback(
    (message: string, tone: ToastItem['tone'] = 'default') => {
      const id = Date.now() + Math.random()
      setToasts((prev) => [...prev.slice(-2), { id, message, tone }])
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id))
      }, 3400)
    },
    [],
  )

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div
        aria-live="polite"
        className="pt-safe pointer-events-none fixed inset-x-0 top-0 z-50 mx-auto flex max-w-[420px] flex-col gap-2 px-4"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={cn(
              'animate-toast-in glass-toast pointer-events-auto flex items-center gap-2.5 rounded-[16px] px-4 py-3 text-[14px] font-medium text-white',
              toast.tone === 'error' &&
                '!bg-[#991B1B]/80 !border-[#FCA5A5]/30',
            )}
          >
            {toast.tone === 'success' ? (
              <CheckCircle2
                className="h-[18px] w-[18px] shrink-0 text-[#4ADE80]"
                aria-hidden="true"
              />
            ) : toast.tone === 'error' ? (
              <AlertCircle
                className="h-[18px] w-[18px] shrink-0 text-[#FCA5A5]"
                aria-hidden="true"
              />
            ) : (
              <Info
                className="h-[18px] w-[18px] shrink-0 text-[#F472B6]"
                aria-hidden="true"
              />
            )}
            <span className="flex-1 leading-snug">{toast.message}</span>
            <button
              type="button"
              aria-label="Dismiss notification"
              onClick={() => dismiss(toast.id)}
              className="inline-flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-full text-white/70 transition-colors hover:bg-white/15 hover:text-white"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useToast(): ToastContextValue {
  return useContext(ToastContext)
}
