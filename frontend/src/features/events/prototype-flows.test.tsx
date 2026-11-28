import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthPage } from '@/pages/auth-page'
import { EventSchedulePage } from '@/pages/event-schedule-page'
import { HomePage } from '@/pages/home-page'
import { OrganizerTasksPage } from '@/pages/organizer-tasks-page'
import { getCurrentUser, signOut } from '@/shared/api/auth'
import { createEventTask, listEventTasks } from '@/shared/api/events'
import { resetMockDb } from '@/shared/api/mock-db'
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

    // Initially Edge AI is selected and overlapping Open APIs is dimmed/unselected
    expect(edgeButton).toHaveAttribute('aria-pressed', 'true')
    expect(apiButton).toHaveAttribute('aria-pressed', 'false')

    // Tapping the dimmed overlapping session switches selection automatically
    fireEvent.click(apiButton!)

    await waitFor(() => {
      expect(apiButton).toHaveAttribute('aria-pressed', 'true')
      expect(edgeButton).toHaveAttribute('aria-pressed', 'false')
    })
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
})
