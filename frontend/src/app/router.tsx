import { lazy, Suspense } from 'react'
import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { AppShell } from '@/app/app-shell'
import { useTranslation } from '@/shared/i18n'

const EventsPage = lazy(() =>
  import('@/pages/events-page').then((m) => ({ default: m.EventsPage })),
)
const MyPlanPage = lazy(() =>
  import('@/pages/my-plan-page').then((m) => ({ default: m.MyPlanPage })),
)
const OrganizerPage = lazy(() =>
  import('@/pages/organizer-page').then((m) => ({ default: m.OrganizerPage })),
)
const ProfilePage = lazy(() =>
  import('@/pages/profile-page').then((m) => ({ default: m.ProfilePage })),
)

function PageFallback() {
  const t = useTranslation()
  return (
    <div className="py-12 text-center text-sm text-muted-foreground">
      {t.app.loading}
    </div>
  )
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        index: true,
        element: (
          <Suspense fallback={<PageFallback />}>
            <EventsPage />
          </Suspense>
        ),
      },
      {
        path: 'my-plan',
        element: (
          <Suspense fallback={<PageFallback />}>
            <MyPlanPage />
          </Suspense>
        ),
      },
      {
        path: 'organizer',
        element: (
          <Suspense fallback={<PageFallback />}>
            <OrganizerPage />
          </Suspense>
        ),
      },
      {
        path: 'profile',
        element: (
          <Suspense fallback={<PageFallback />}>
            <ProfilePage />
          </Suspense>
        ),
      },
    ],
  },
])

export function AppRouter() {
  return <RouterProvider router={router} />
}
