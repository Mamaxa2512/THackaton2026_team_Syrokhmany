import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { EventDetailsPage } from '@/pages/event-details-page'
import { ToastProvider } from '@/shared/ui/toast'

const mocks = vi.hoisted(() => ({
  createEvent: vi.fn(),
  createOrganizer: vi.fn(),
  updateEvent: vi.fn(),
}))

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
}))

vi.mock('@/features/auth/use-auth', () => ({
  useCurrentUser: () => ({
    data: {
      id: 'user-123',
      email: 'ada@example.com',
      name: 'Ada Admin',
    },
    isPending: false,
  }),
}))

vi.mock('@/features/events/use-events', () => ({
  useCreateEvent: () => ({
    mutateAsync: mocks.createEvent,
    isPending: false,
  }),
  useEventDetail: () => ({ data: undefined }),
  useMyOrganizers: () => ({
    data: [],
    isPending: false,
    isError: false,
  }),
  useUpdateEvent: () => ({
    mutateAsync: mocks.updateEvent,
    isPending: false,
  }),
}))

vi.mock('@/features/organizers/use-organizers', () => ({
  useCreateOrganizer: () => ({
    mutateAsync: mocks.createOrganizer,
    isPending: false,
  }),
}))

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/organizer/events/new']}>
          <EventDetailsPage />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  )
}

describe('event details page', () => {
  beforeEach(() => {
    mocks.createEvent.mockReset().mockResolvedValue({ slug: 'community-meetup' })
    mocks.createOrganizer.mockReset().mockResolvedValue({
      id: 'organizer-id',
      name: "Ada Admin's event team",
      slug: 'personal-events-user123',
    })
    mocks.updateEvent.mockReset()
  })

  it('creates an owner team automatically when saving the first event', async () => {
    renderPage()

    fireEvent.change(await screen.findByLabelText('Event name'), {
      target: { value: 'Community Meetup' },
    })
    fireEvent.change(screen.getByLabelText('Description'), {
      target: { value: 'A meetup for local developers.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save event' }))

    await waitFor(() => {
      expect(mocks.createOrganizer).toHaveBeenCalledWith({
        name: "Ada Admin's event team",
        slug: 'personal-events-user123',
      })
      expect(mocks.createEvent).toHaveBeenCalledWith(
        expect.objectContaining({
          organizerId: 'organizer-id',
          title: 'Community Meetup',
          description: 'A meetup for local developers.',
        }),
      )
    })
  })
})
