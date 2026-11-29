import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthPage } from '@/pages/auth-page'
import { EventDetailsPage } from '@/pages/event-details-page'
import { EventPassPage } from '@/pages/event-pass-page'
import { EventSchedulePage } from '@/pages/event-schedule-page'
import { HomePage } from '@/pages/home-page'
import { OrganizerAttendancePage } from '@/pages/organizer-attendance-page'
import { OrganizerSendPage } from '@/pages/organizer-send-page'
import { OrganizerTasksPage } from '@/pages/organizer-tasks-page'
import {
  checkInParticipant,
  getEventAttendance,
  parseQrPassCode,
} from '@/shared/api/attendance'
import { getCurrentUser, signOut } from '@/shared/api/auth'
import {
  listMyEvents,
  createEventTask,
  getEventBySlug,
  listEventTasks,
} from '@/shared/api/events'
import { resetMockDb } from '@/shared/api/mock-db'
import {
  getFolderWithNotes,
  listNoteFolders,
  reorderNoteFolders,
  reorderNotes,
} from '@/shared/api/notes'
import { ToastProvider } from '@/shared/ui/toast'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: true,
  mockDelay: async () => {},
}))

function renderWithProviders(
  ui: React.ReactNode,
  initialEntries: string[] = ['/'],
) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  localStorage.clear()
  resetMockDb()
})

describe('DT Events prototype flows', () => {
  it('renders Home with live, upcoming, and ended events plus feedback CTA', async () => {
    renderWithProviders(<HomePage />)

    expect(
      await screen.findByText('Telekom Developer Day'),
    ).toBeInTheDocument()
    expect(screen.getByText('AI Hackathon Spring')).toBeInTheDocument()
    expect(screen.getByText('Cloud Native Workshop')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Share feedback' }),
    ).toBeInTheDocument()
  })

  it('requires an event name and description before saving', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/organizer/events/new" element={<EventDetailsPage />} />
      </Routes>,
      ['/organizer/events/new'],
    )

    fireEvent.click(await screen.findByRole('button', { name: 'Save event' }))

    expect(await screen.findByText('Enter an event name')).toBeInTheDocument()
    expect(screen.getByText('Enter an event description')).toBeInTheDocument()
  })

  it('saves an event to mock data when its name and description are provided', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/organizer/events/new" element={<EventDetailsPage />} />
      </Routes>,
      ['/organizer/events/new'],
    )

    fireEvent.change(await screen.findByLabelText('Event name'), {
      target: { value: 'Community Meetup' },
    })
    fireEvent.change(screen.getByLabelText('Description'), {
      target: { value: 'A meetup for local developers.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save event' }))

    await waitFor(async () => {
      const events = await listMyEvents()
      expect(events.some((event) => event.title === 'Community Meetup')).toBe(true)
    })

    const savedEvent = await getEventBySlug('community-meetup')
    expect(savedEvent?.description).toBe('A meetup for local developers.')
    expect(savedEvent?.team.some((member) => member.isOwner)).toBe(true)
  })

  it('auto-switches overlapping sessions on Schedule without modal', async () => {
    renderWithProviders(
      <Routes>
        <Route path="/events/:slug/schedule" element={<EventSchedulePage />} />
      </Routes>,
      ['/events/telekom-dev-day/schedule'],
    )

    const edgeAi = await screen.findByText('Edge AI on Telekom Cloud')
    const openApis = screen.getByText('Open APIs for partners')

    const edgeButton = edgeAi.closest('button')
    const apiButton = openApis.closest('button')
    expect(edgeButton).not.toBeNull()
    expect(apiButton).not.toBeNull()

    expect(edgeButton).toHaveAttribute('aria-pressed', 'true')
    expect(apiButton).toHaveAttribute('aria-pressed', 'false')

    fireEvent.click(apiButton!)

    await waitFor(() => {
      expect(apiButton).toHaveAttribute('aria-pressed', 'true')
      expect(edgeButton).toHaveAttribute('aria-pressed', 'false')
    })
  })

  it('shows the time remaining until an upcoming event on its schedule', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-11-29T04:34:00Z'))

    try {
      renderWithProviders(
        <Routes>
          <Route path="/events/:slug/schedule" element={<EventSchedulePage />} />
        </Routes>,
        ['/events/ai-hackathon-spring/schedule'],
      )

      expect(await screen.findByRole('status')).toHaveTextContent(
        'Starts in 103 days',
      )
    } finally {
      vi.useRealTimers()
    }
  })

  it('signs in a user via 8-digit email verification code', async () => {
    await signOut()
    expect(await getCurrentUser()).toBeNull()

    renderWithProviders(
      <Routes>
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/" element={<div>Home destination</div>} />
      </Routes>,
      ['/auth'],
    )

    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'demo.user@telekom.de' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send 8-digit code' }))

    const codeInput = await screen.findByLabelText('8-digit verification code')
    fireEvent.change(codeInput, { target: { value: '48291037' } })
    fireEvent.click(
      screen.getByRole('button', { name: 'Verify & sign in' }),
    )

    expect(await screen.findByText('Home destination')).toBeInTheDocument()
    const currentUser = await getCurrentUser()
    expect(currentUser?.email).toBe('demo.user@telekom.de')
  })

  it('lists and creates organizer tasks for an event', async () => {
    await createEventTask('ai-hackathon-spring', {
      title: 'Test AV cables at Main Stage',
      description: 'Verify HDMI adapters before keynote',
      assigneeId: 'user-klara',
      dueAt: new Date(Date.now() + 86400000).toISOString(),
    })

    const tasks = await listEventTasks('ai-hackathon-spring')
    expect(
      tasks.some((t) => t.title === 'Test AV cables at Main Stage'),
    ).toBe(true)

    renderWithProviders(
      <Routes>
        <Route
          path="/organizer/events/:slug/tasks"
          element={<OrganizerTasksPage />}
        />
      </Routes>,
      ['/organizer/events/ai-hackathon-spring/tasks'],
    )

    expect(
      await screen.findByText('Test AV cables at Main Stage'),
    ).toBeInTheDocument()
  })

  it('provides full agenda, tracks, and perks for AI Hackathon Spring', async () => {
    const hackathon = await getEventBySlug('ai-hackathon-spring')
    expect(hackathon.agenda.length).toBeGreaterThanOrEqual(8)
    expect(hackathon.tracks.length).toBe(3)
    expect(hackathon.perks.length).toBeGreaterThanOrEqual(2)
    expect(hackathon.description.length).toBeGreaterThan(150)
  })

  it('renders a real scannable SVG QR pass and tracks attendee + staff check-in', async () => {
    expect(
      parseQrPassCode(
        'https://dt-events.local/organizer/events/telekom-dev-day/attendance?scan=DT-DEV-1003',
      ),
    ).toBe('DT-DEV-1003')

    const before = await getEventAttendance('telekom-dev-day')
    expect(before.attendeesRegistered).toBeGreaterThan(0)
    expect(before.staffTotal).toBe(5)
    expect(before.staffCheckedIn).toBe(4)

    // Check in both a waiting attendee and a waiting staff member via QR code
    const attendeeRes = await checkInParticipant('telekom-dev-day', {
      passCode:
        'https://dt-events.local/organizer/events/telekom-dev-day/attendance?scan=DT-DEV-1003',
    })
    expect(attendeeRes.alreadyCheckedIn).toBe(false)
    expect(attendeeRes.summary.attendeesCheckedIn).toBe(
      before.attendeesCheckedIn + 1,
    )

    const staffRes = await checkInParticipant('telekom-dev-day', {
      passCode: 'STF-DT-0005',
    })
    expect(staffRes.alreadyCheckedIn).toBe(false)
    expect(staffRes.summary.staffCheckedIn).toBe(5)

    renderWithProviders(
      <Routes>
        <Route path="/events/:slug/pass" element={<EventPassPage />} />
      </Routes>,
      ['/events/telekom-dev-day/pass'],
    )

    const qrImg = await screen.findByRole('img', {
      name: /Check-in QR code DT-DEV-8421/i,
    })
    expect(qrImg.querySelectorAll('rect').length).toBeGreaterThan(100)
  })

  it('renders Attendance console with 1-tap staff self check-in and QR scanner sheet', async () => {
    renderWithProviders(
      <Routes>
        <Route
          path="/organizer/events/:slug/attendance"
          element={<OrganizerAttendancePage />}
        />
      </Routes>,
      ['/organizer/events/telekom-dev-day/attendance'],
    )

    expect(await screen.findByText('Jonas Lindner')).toBeInTheDocument()
    expect(screen.getByText('Lea S.')).toBeInTheDocument()

    // 1-tap staff self check-in toggle (initially on-site -> Leave site -> I'm on-site)
    const leaveSiteBtn = await screen.findByRole('button', {
      name: 'Leave site',
    })
    fireEvent.click(leaveSiteBtn)

    const imOnSiteBtn = await screen.findByRole('button', {
      name: "I'm on-site",
    })
    expect(imOnSiteBtn).toBeInTheDocument()

    fireEvent.click(imOnSiteBtn)
    expect(
      await screen.findByRole('button', { name: 'Leave site' }),
    ).toBeInTheDocument()

    // Open QR scanner sheet and check in an attendee via pass code fallback
    fireEvent.click(
      screen.getAllByRole('button', { name: /Scan Attendee QR Pass/i })[0],
    )
    const passInput = await screen.findByLabelText(/Or enter pass code/i)
    fireEvent.change(passInput, { target: { value: 'DT-DEV-1003' } })
    fireEvent.click(screen.getByRole('button', { name: 'Verify & check in' }))

    expect(
      await screen.findByText('Last check-in: Jonas Lindner'),
    ).toBeInTheDocument()
  })

  it('lets event staff open the announcement composer from attendance', async () => {
    renderWithProviders(
      <Routes>
        <Route
          path="/organizer/events/:slug/attendance"
          element={<OrganizerAttendancePage />}
        />
        <Route
          path="/organizer/events/:slug/send"
          element={<OrganizerSendPage />}
        />
      </Routes>,
      ['/organizer/events/telekom-dev-day/attendance'],
    )

    fireEvent.click(
      await screen.findByRole('button', { name: 'Send an announcement' }),
    )

    expect(
      await screen.findByRole('heading', { name: 'Announcements' }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Announcement')).toHaveValue('')
  })

  it('persists reordered note folders and notes', async () => {
    const folders = await listNoteFolders()
    const reversedFolderIds = [...folders].reverse().map((f) => f.id)
    const reorderedFolders = await reorderNoteFolders(reversedFolderIds)
    expect(reorderedFolders.map((f) => f.id)).toEqual(reversedFolderIds)

    const { notes } = await getFolderWithNotes('folder-telekom-dev-day')
    const reversedNoteIds = [...notes].reverse().map((n) => n.id)
    const reorderedNotes = await reorderNotes(
      'folder-telekom-dev-day',
      reversedNoteIds,
    )
    expect(reorderedNotes.map((n) => n.id)).toEqual(reversedNoteIds)
  })
})
