import { lazy } from 'react'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router-dom'
import { AppShell } from '@/app/app-shell'

const HomePage = lazy(() =>
  import('@/pages/home-page').then((m) => ({ default: m.HomePage })),
)
const AuthPage = lazy(() =>
  import('@/pages/auth-page').then((m) => ({ default: m.AuthPage })),
)
const JoinEventPage = lazy(() =>
  import('@/pages/join-event-page').then((m) => ({ default: m.JoinEventPage })),
)
const NotesPage = lazy(() =>
  import('@/pages/notes-page').then((m) => ({ default: m.NotesPage })),
)
const NotesFolderPage = lazy(() =>
  import('@/pages/notes-folder-page').then((m) => ({ default: m.NotesFolderPage })),
)
const ProfilePage = lazy(() =>
  import('@/pages/profile-page').then((m) => ({ default: m.ProfilePage })),
)
const EventNowPage = lazy(() =>
  import('@/pages/event-now-page').then((m) => ({ default: m.EventNowPage })),
)
const EventOverviewPage = lazy(() =>
  import('@/pages/event-overview-page').then((m) => ({ default: m.EventOverviewPage })),
)
const EventSchedulePage = lazy(() =>
  import('@/pages/event-schedule-page').then((m) => ({ default: m.EventSchedulePage })),
)
const EventSpeechesPage = lazy(() =>
  import('@/pages/event-speeches-page').then((m) => ({
    default: m.EventSpeechesPage,
  })),
)
const EventUpdatesPage = lazy(() =>
  import('@/pages/event-updates-page').then((m) => ({ default: m.EventUpdatesPage })),
)
const EventPassPage = lazy(() =>
  import('@/pages/event-pass-page').then((m) => ({ default: m.EventPassPage })),
)
const EventFeedbackPage = lazy(() =>
  import('@/pages/event-feedback-page').then((m) => ({ default: m.EventFeedbackPage })),
)
const EventQuestionsPage = lazy(() =>
  import('@/pages/event-questions-page').then((m) => ({
    default: m.EventQuestionsPage,
  })),
)
const EventExpectationsPage = lazy(() =>
  import('@/pages/event-expectations-page').then((m) => ({
    default: m.EventExpectationsPage,
  })),
)
const EventDetailsPage = lazy(() =>
  import('@/pages/event-details-page').then((m) => ({ default: m.EventDetailsPage })),
)
const OrganizerOverviewPage = lazy(() =>
  import('@/pages/organizer-overview-page').then((m) => ({
    default: m.OrganizerOverviewPage,
  })),
)
const OrganizerAgendaPage = lazy(() =>
  import('@/pages/organizer-agenda-page').then((m) => ({
    default: m.OrganizerAgendaPage,
  })),
)
const OrganizerAttendancePage = lazy(() =>
  import('@/pages/organizer-attendance-page').then((m) => ({
    default: m.OrganizerAttendancePage,
  })),
)
const OrganizerQuestionsPage = lazy(() =>
  import('@/pages/organizer-questions-page').then((m) => ({
    default: m.OrganizerQuestionsPage,
  })),
)
const OrganizerSendPage = lazy(() =>
  import('@/pages/organizer-send-page').then((m) => ({ default: m.OrganizerSendPage })),
)
const OrganizerTasksPage = lazy(() =>
  import('@/pages/organizer-tasks-page').then((m) => ({
    default: m.OrganizerTasksPage,
  })),
)
const OrganizerNewTaskPage = lazy(() =>
  import('@/pages/organizer-new-task-page').then((m) => ({
    default: m.OrganizerNewTaskPage,
  })),
)
const OrganizerSettingsPage = lazy(() =>
  import('@/pages/organizer-settings-page').then((m) => ({
    default: m.OrganizerSettingsPage,
  })),
)
const OrganizerInvitationPage = lazy(() =>
  import('@/pages/organizer-invitation-page').then((m) => ({
    default: m.OrganizerInvitationPage,
  })),
)

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'auth', element: <AuthPage /> },
      { path: 'join', element: <JoinEventPage /> },
      { path: 'notes', element: <NotesPage /> },
      { path: 'notes/:folderId', element: <NotesFolderPage /> },
      { path: 'profile', element: <ProfilePage /> },
      { path: 'invitations/:invitationId', element: <OrganizerInvitationPage /> },

      // Attendee event routes
      { path: 'events/:slug', element: <EventOverviewPage /> },
      { path: 'events/:slug/now', element: <EventNowPage /> },
      { path: 'events/:slug/schedule', element: <EventSchedulePage /> },
      { path: 'events/:slug/speeches', element: <EventSpeechesPage /> },
      { path: 'events/:slug/updates', element: <EventUpdatesPage /> },
      { path: 'events/:slug/pass', element: <EventPassPage /> },
      { path: 'events/:slug/feedback', element: <EventFeedbackPage /> },
      { path: 'events/:slug/questions', element: <EventQuestionsPage /> },
      { path: 'events/:slug/expectations', element: <EventExpectationsPage /> },

      // Organizer routes
      { path: 'organizer/events/new', element: <EventDetailsPage /> },
      { path: 'organizer/events/:slug', element: <OrganizerOverviewPage /> },
      {
        path: 'organizer/events/:slug/agenda',
        element: <OrganizerAgendaPage />,
      },
      {
        path: 'organizer/events/:slug/speeches',
        element: <EventSpeechesPage />,
      },
      {
        path: 'organizer/events/:slug/attendance',
        element: <OrganizerAttendancePage />,
      },
      {
        path: 'organizer/events/:slug/questions',
        element: <OrganizerQuestionsPage />,
      },
      { path: 'organizer/events/:slug/edit', element: <EventDetailsPage /> },
      { path: 'organizer/events/:slug/send', element: <OrganizerSendPage /> },
      { path: 'organizer/events/:slug/tasks', element: <OrganizerTasksPage /> },
      { path: 'organizer/events/:slug/tasks/new', element: <OrganizerNewTaskPage /> },
      { path: 'organizer/events/:slug/settings', element: <OrganizerSettingsPage /> },

      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])

export function AppRouter() {
  return <RouterProvider router={router} />
}
