import { Suspense } from 'react'
import { Outlet, ScrollRestoration } from 'react-router-dom'

function PageFallback() {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-background">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-border border-t-primary" />
    </div>
  )
}

export function AppShell() {
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <Suspense fallback={<PageFallback />}>
        <Outlet />
      </Suspense>
      <ScrollRestoration />
    </div>
  )
}
