import { Suspense } from 'react'
import { Outlet, ScrollRestoration } from 'react-router-dom'
import { EventAnnouncementPopup } from './event-announcement-popup'

function PageFallback() {
  return (
    <div className="flex min-h-dvh items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-border border-t-primary" />
    </div>
  )
}

export function AppShell() {
  return (
    <div className="min-h-dvh text-foreground">
      <Suspense fallback={<PageFallback />}>
        <Outlet />
      </Suspense>
      <EventAnnouncementPopup />
      <ScrollRestoration />
    </div>
  )
}
