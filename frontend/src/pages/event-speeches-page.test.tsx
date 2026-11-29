import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AgendaItem, EventDetail } from '@/entities/domain'
import { EventSpeechesPage } from './event-speeches-page'

const mocks = vi.hoisted(() => ({
  useEventDetail: vi.fn(),
  useEventSpeeches: vi.fn(),
  useUpdateAgendaSpeech: vi.fn(),
  updateSpeech: vi.fn(),
}))

vi.mock('@/features/events/use-events', () => ({
  useEventDetail: mocks.useEventDetail,
  useEventSpeeches: mocks.useEventSpeeches,
  useUpdateAgendaSpeech: mocks.useUpdateAgendaSpeech,
}))

const keynote: AgendaItem = {
  id: 'keynote',
  title: 'Keynote on 5G networks',
  type: 'MAIN_PROGRAM',
  order: 0,
  timeSlot: {
    startAt: '2027-01-15T09:00:00Z',
    endAt: '2027-01-15T09:45:00Z',
    timezone: 'Europe/Berlin',
  },
  format: 'TALK',
  room: {
    id: 'main-hall',
    name: 'Main Hall',
    floor: 'Ground floor',
    capacity: 200,
    mapX: 0.5,
    mapY: 0.5,
  },
  speakers: [
    {
      role: 'HOST',
      speaker: {
        id: 'speaker-anna',
        name: 'Anna Keller',
        bio: 'Network architect.',
        company: 'Telekom',
        links: null,
      },
    },
  ],
  speechText: 'Welcome to the event.\nToday we explore 5G networks.',
}

const unassignedTalk: AgendaItem = {
  id: 'unassigned-talk',
  title: 'Future of APIs',
  type: 'SESSION',
  order: 1,
  timeSlot: {
    startAt: '2027-01-15T10:00:00Z',
    endAt: '2027-01-15T10:30:00Z',
    timezone: 'Europe/Berlin',
  },
  format: 'TALK',
  speakers: [],
}

const event: EventDetail = {
  id: 'event-1',
  slug: 'tech-summit',
  title: 'Tech Summit',
  description: 'Technology conference',
  type: 'CONFERENCE',
  status: 'PUBLISHED',
  visibility: 'PUBLIC',
  startAt: '2027-01-15T09:00:00Z',
  endAt: '2027-01-15T18:00:00Z',
  timezone: 'Europe/Berlin',
  defaultLanguage: 'EN',
  registrationRequired: true,
  role: 'ORGANIZER',
  isRegistered: true,
  feedbackSubmitted: false,
  registeredCount: 20,
  inPlansCount: 5,
  tracks: [],
  agenda: [
    keynote,
    unassignedTalk,
    {
      id: 'break',
      title: 'Coffee break',
      type: 'BREAK',
      order: 2,
      timeSlot: {
        startAt: '2027-01-15T10:30:00Z',
        endAt: '2027-01-15T10:45:00Z',
        timezone: 'Europe/Berlin',
      },
      speakers: [],
    },
  ],
  perks: [],
  team: [],
  selectedAgendaItemIds: [],
}

function renderPage(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/events/:slug/speeches" element={<EventSpeechesPage />} />
        <Route
          path="/organizer/events/:slug/speeches"
          element={<EventSpeechesPage />}
        />
      </Routes>
    </MemoryRouter>,
  )
}

describe('EventSpeechesPage', () => {
  beforeEach(() => {
    mocks.useEventDetail.mockReset().mockReturnValue({
      data: event,
      isPending: false,
      isError: false,
    })
    mocks.useEventSpeeches.mockReset().mockReturnValue({
      data: event.agenda.filter(
        (item) =>
          item.format === 'TALK' || (item.speakers?.length ?? 0) > 0,
      ),
      isPending: false,
      isError: false,
    })
    mocks.updateSpeech.mockReset().mockResolvedValue(undefined)
    mocks.useUpdateAgendaSpeech.mockReset().mockReturnValue({
      mutateAsync: mocks.updateSpeech,
      isPending: false,
    })
  })

  it('lists talks with their schedule entries and linked speakers', () => {
    renderPage('/organizer/events/tech-summit/speeches')

    expect(
      screen.getByRole('heading', { name: 'Keynote on 5G networks' }),
    ).toBeInTheDocument()
    expect(screen.getAllByText('Linked schedule entry')).toHaveLength(2)
    expect(screen.getByText('Main Hall')).toBeInTheDocument()
    expect(screen.getByText('Anna Keller')).toBeInTheDocument()
    expect(screen.getByText('Host')).toBeInTheDocument()
    expect(screen.getByText('Future of APIs')).toBeInTheDocument()
    expect(screen.getByText('No speakers assigned yet.')).toBeInTheDocument()
    expect(screen.queryByText('Coffee break')).not.toBeInTheDocument()
  })

  it('shows the speech text read-only to staff', () => {
    renderPage('/events/tech-summit/speeches')

    expect(
      screen.getByRole('heading', { name: 'Speeches & speakers' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Welcome to the event\./),
    ).toBeInTheDocument()
    expect(screen.queryAllByRole('textbox')).toHaveLength(0)
  })

  it('lets organizers edit and save the full speech text', async () => {
    renderPage('/organizer/events/tech-summit/speeches')

    fireEvent.change(screen.getAllByLabelText('Speech text')[0], {
      target: { value: 'Revised full speech.' },
    })
    fireEvent.click(
      screen.getAllByRole('button', { name: 'Save speech text' })[0],
    )

    await waitFor(() => {
      expect(mocks.updateSpeech).toHaveBeenCalledWith({
        sessionId: 'keynote',
        speechText: 'Revised full speech.',
      })
    })
  })
})
