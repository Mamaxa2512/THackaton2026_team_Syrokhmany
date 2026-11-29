import { WifiOff } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { cn } from '@/shared/lib/cn'
import { Header } from '@/shared/ui/header'
import { TabBar, type TabBarRole } from '@/shared/ui/tab-bar'

export interface ScreenLayoutProps {
  headerVariant?: 'home' | 'back' | 'none'
  title?: string
  onBack?: () => void
  tabRole?: TabBarRole | null
  activeTab?: string | null
  eventSlug?: string
  bottomAction?: ReactNode
  children: ReactNode
  contentClassName?: string
  noHorizontalPadding?: boolean
}

export function ScreenLayout({
  headerVariant = 'back',
  title,
  onBack,
  tabRole = 'global',
  activeTab = null,
  eventSlug,
  bottomAction,
  children,
  contentClassName,
  noHorizontalPadding = false,
}: ScreenLayoutProps) {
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

  return (
    <div className={cn('flex min-h-dvh flex-col text-foreground', tabRole && 'md:flex-row')}>
      {tabRole && (
        <TabBar
          role={tabRole}
          activeKey={activeTab}
          eventSlug={eventSlug}
          placement="top"
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="mx-auto w-full max-w-[430px] md:mx-0 md:max-w-none">
          {headerVariant !== 'none' && (
            <Header variant={headerVariant} title={title} onBack={onBack} />
          )}
        </div>

        {!isOnline && (
          <div
            role="status"
            className="flex items-center justify-center gap-2 bg-warning-surface px-4 py-1.5 text-xs font-medium text-warning-foreground backdrop-blur"
          >
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>You are offline — showing cached data.</span>
          </div>
        )}

        <main
          className={cn(
            'mx-auto flex w-full max-w-[430px] flex-1 flex-col md:mx-0 md:max-w-none',
            !noHorizontalPadding && 'px-4 md:px-8 lg:px-10 xl:px-12',
            tabRole ? (bottomAction ? 'pb-44 md:pb-12' : 'pb-28 md:pb-12') : 'pb-10',
            contentClassName,
          )}
        >
          {children}

          {bottomAction && (
            <div className="mt-auto hidden pt-6 md:block">{bottomAction}</div>
          )}
        </main>
      </div>

      {bottomAction && (
        <div
          className={cn(
            'fixed inset-x-0 z-20 bg-gradient-to-t from-background via-background/90 to-transparent px-4 pt-4 pb-3 md:hidden',
            tabRole ? 'bottom-[78px]' : 'bottom-0 pb-safe',
          )}
        >
          <div className="mx-auto max-w-[430px]">{bottomAction}</div>
        </div>
      )}

      {tabRole && (
        <TabBar
          role={tabRole}
          activeKey={activeTab}
          eventSlug={eventSlug}
          placement="bottom"
        />
      )}
    </div>
  )
}
