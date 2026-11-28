import { Download, Share, X } from 'lucide-react'
import { useEffect, useState } from 'react'

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

interface NavigatorWithStandalone extends Navigator {
  standalone?: boolean
}

const DISMISS_STORAGE_KEY = 'dt-events-pwa-banner-dismissed'

function isRunningStandalone(): boolean {
  if (typeof window === 'undefined') return false
  const nav = navigator as NavigatorWithStandalone
  return (
    window.matchMedia?.('(display-mode: standalone)').matches === true ||
    nav.standalone === true
  )
}

function isIosBrowser(): boolean {
  if (typeof navigator === 'undefined') return false
  return /iphone|ipad|ipod/i.test(navigator.userAgent)
}

export function PwaInstallBanner() {
  const [deferredPrompt, setDeferredPrompt] =
    useState<BeforeInstallPromptEvent | null>(null)
  const [dismissed, setDismissed] = useState<boolean>(() => {
    if (typeof window === 'undefined') return true
    try {
      return window.localStorage.getItem(DISMISS_STORAGE_KEY) === '1'
    } catch {
      return false
    }
  })

  const standalone = isRunningStandalone()
  const ios = isIosBrowser()

  useEffect(() => {
    if (standalone || dismissed) return

    const handleBeforeInstallPrompt = (event: Event) => {
      event.preventDefault()
      setDeferredPrompt(event as BeforeInstallPromptEvent)
    }

    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
    return () => {
      window.removeEventListener(
        'beforeinstallprompt',
        handleBeforeInstallPrompt,
      )
    }
  }, [dismissed, standalone])

  if (standalone || dismissed) return null
  if (!deferredPrompt && !ios) return null

  const handleDismiss = () => {
    setDismissed(true)
    try {
      window.localStorage.setItem(DISMISS_STORAGE_KEY, '1')
    } catch {
      // Ignore private mode storage errors
    }
  }

  const handleInstall = async () => {
    if (!deferredPrompt) return
    await deferredPrompt.prompt()
    const choice = await deferredPrompt.userChoice
    if (choice.outcome === 'accepted') {
      handleDismiss()
    }
    setDeferredPrompt(null)
  }

  return (
    <aside
      aria-label="Install DT Events app"
      className="glass-panel flex items-center justify-between gap-3 rounded-[18px] p-3.5"
    >
      <div className="flex min-w-0 items-center gap-3">
        <img
          src="/pwa-192x192.png"
          alt=""
          aria-hidden="true"
          className="h-10 w-10 shrink-0 rounded-[11px] shadow-sm"
        />
        <div className="min-w-0">
          <p className="truncate text-[14px] font-bold text-foreground">
            Add DT Events to Home Screen
          </p>
          {deferredPrompt ? (
            <p className="truncate text-[12px] text-muted-foreground">
              Install for full-screen PWA & offline schedule
            </p>
          ) : (
            <p className="flex items-center gap-1 text-[12px] text-muted-foreground">
              <span>Tap</span>
              <Share className="inline h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Share → Add to Home Screen</span>
            </p>
          )}
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        {deferredPrompt && (
          <button
            type="button"
            onClick={() => void handleInstall()}
            className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-[10px] bg-primary px-3 text-[12px] font-semibold text-white transition-transform active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Install
          </button>
        )}
        <button
          type="button"
          onClick={handleDismiss}
          aria-label="Dismiss install banner"
          className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-full text-muted-foreground hover:bg-black/5 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </aside>
  )
}
