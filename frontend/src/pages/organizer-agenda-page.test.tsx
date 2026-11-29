import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AgendaItem } from '@/entities/domain'
import type { AgendaItemCreatePayload } from '@/shared/api/agenda'
import { OrganizerAgendaPage } from '@/pages/organizer-agenda-page'
import { ToastProvider } from '@/shared/ui/toast'

const mocks = vi.hoisted(() => ({
  agenda: [] as AgendaItem[],
  createAgendaItem: vi.fn(),
}))

vi.mock('@/features/events/use-events', () => ({
  useEventDetail: () => ({
    data: {
      id: 'event-id',
      slug: 'tech-summit',
      title: 'Tech Summit',
      status: 'DRAFT',
      timezone: 'Europe/Berlin',
      defaultLanguage: 'EN',
    },
    isPending: false,
    isError: false,
  }),
  useManagedAgenda: () => ({
    data: mocks.agenda,
    isPending: false,
    isError: false,
  }),
  useCreateAgendaItem: () => ({
    mutateAsync: mocks.createAgendaItem,
    isPending: false,
  }),
}))

function renderPage() {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={['/organizer/events/tech-summit/agenda']}>
        <Routes>
          <Route
            path="/organizer/events/:slug/agenda"
            element={<OrganizerAgendaPage />}
          />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  )
}

describe('organizer agenda page', () => {
  beforeEach(() => {
    mocks.agenda = []
    mocks.createAgendaItem.mockReset().mockImplementation(
      async (payload: AgendaItemCreatePayload) => {
        const created: AgendaItem = {
          id: 'agenda-item-1',
          title: payload.title,
          type: payload.type,
          order: payload.order,
          timeSlot: payload.timeSlot,
          description: payload.session?.description,
          format: payload.session?.format,
          status: payload.session?.status,
          language: payload.session?.language,
          speakers: [],
        }
        mocks.agenda = [created]
        return created
      },
    )
  })

  it('creates and displays a session using the event timezone', async () => {
    renderPage()

    fireEvent.change(screen.getByLabelText('Title'), {
      target: { value: 'Opening talk' },
    })
    fireEvent.change(screen.getByLabelText('Starts'), {
      target: { value: '2027-01-15T10:00' },
    })
    fireEvent.change(screen.getByLabelText('Ends'), {
      target: { value: '2027-01-15T11:00' },
    })
    fireEvent.change(screen.getByLabelText('Description (optional)'), {
      target: { value: 'Welcome to the event.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Add to schedule' }))

    await waitFor(() => {
      expect(mocks.createAgendaItem).toHaveBeenCalledWith({
        title: 'Opening talk',
        type: 'SESSION',
        order: 0,
        timeSlot: {
          startAt: '2027-01-15T09:00:00.000Z',
          endAt: '2027-01-15T10:00:00.000Z',
          timezone: 'Europe/Berlin',
        },
        session: {
          description: 'Welcome to the event.',
          format: 'TALK',
          status: 'SCHEDULED',
          language: 'EN',
        },
      })
    })

    expect(await screen.findByText('Opening talk')).toBeInTheDocument()
  })
})
