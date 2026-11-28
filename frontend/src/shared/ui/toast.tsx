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

  const showToast = useCallback(
    (message: string, tone: ToastItem['tone'] = 'default') => {
      const id = Date.now() + Math.random()
      setToasts((prev) => [...prev.slice(-2), { id, message, tone }])
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id))
      }, 3200)
    },
    [],
  )

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-24 z-50 mx-auto flex max-w-[400px] flex-col gap-2 px-4 md:bottom-6"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={cn(
              'pointer-events-auto rounded-[12px] px-4 py-3 text-[14px] font-medium shadow-lg',
              toast.tone === 'error'
                ? 'bg-destructive text-white'
                : toast.tone === 'success'
                  ? 'bg-dark-card text-white'
                  : 'bg-dark-card text-white',
            )}
          >
            {toast.message}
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
