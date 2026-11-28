import { CalendarDays, ClipboardList, ShieldCheck, User, WifiOff } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useTranslation } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'

export function AppShell() {
  const t = useTranslation()
  const [isOnline, setIsOnline] = useState(
    typeof navigator !== 'undefined' ? navigator.onLine : true,
  )

  useEffect(() => {
    const handleOnline = () => setIsOnline(true)
    const handleOffline = () => setIsOnline(false)

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  const navItems = [
    { to: '/', label: t.nav.events, icon: CalendarDays, end: true },
    { to: '/my-plan', label: t.nav.myPlan, icon: ClipboardList, end: false },
    { to: '/organizer', label: t.nav.staff, icon: ShieldCheck, end: false },
    { to: '/profile', label: t.nav.profile, icon: User, end: false },
  ]

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b border-border bg-background/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-2xl items-center justify-between px-4">
          <div className="flex items-center gap-2">
            <span
              className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground"
              aria-hidden="true"
            >
              T
            </span>
            <span className="text-base font-semibold tracking-tight">
              {t.app.brand}
            </span>
          </div>
          <span className="text-xs text-muted-foreground">{t.app.subtitle}</span>
        </div>

        {!isOnline && (
          <div
            role="status"
            className="flex items-center justify-center gap-2 bg-amber-100 px-4 py-1.5 text-xs font-medium text-amber-950"
          >
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t.app.offlineBanner}</span>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-2xl flex-1 px-4 pt-4 pb-24">
        <Outlet />
      </main>

      <nav
        aria-label="Primary navigation"
        className="pb-safe fixed inset-x-0 bottom-0 z-20 border-t border-border bg-background/95 backdrop-blur"
      >
        <ul className="mx-auto grid max-w-2xl grid-cols-4 px-2 pt-1">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    'flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-lg px-2 py-1 text-xs font-medium transition-colors',
                    isActive
                      ? 'text-primary'
                      : 'text-muted-foreground hover:text-foreground',
                  )
                }
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
