import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  createAgendaItem,
  listEventSpeeches,
  listManagedAgenda,
  updateAgendaSessionSpeech,
  type AgendaItemCreatePayload,
} from '@/shared/api/agenda'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('agenda API contract', () => {
  it('loads the full organizer agenda through the paginated management endpoint', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ items: [], total: 0, limit: 100, offset: 0 }),
    )

    await expect(listManagedAgenda('event-id')).resolves.toEqual([])
    expect(fetchMock.mock.calls[0][0]).toBe(
      '/api/v1/events/event-id/agenda-items?limit=100&offset=0',
    )
  })

  it('loads private speech manuscripts through the staff-protected endpoint', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ items: [], total: 0, limit: 100, offset: 0 }),
    )

    await expect(listEventSpeeches('event-id')).resolves.toEqual([])
    expect(fetchMock.mock.calls[0][0]).toBe(
      '/api/v1/events/event-id/speeches?limit=100&offset=0',
    )
  })

  it('updates a speech manuscript through the session management endpoint', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}))

    await updateAgendaSessionSpeech('session-id', 'Full speech text.')

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/sessions/session-id')
    expect(fetchMock.mock.calls[0][1]?.method).toBe('PATCH')
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({
      speechText: 'Full speech text.',
    })
  })

  it('creates a scheduled session using the event agenda endpoint', async () => {
    const payload: AgendaItemCreatePayload = {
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
    }
    fetchMock.mockResolvedValue(
      jsonResponse({
        id: 'agenda-item-id',
        ...payload,
        eventId: 'event-id',
        speakers: [],
      }),
    )

    await createAgendaItem('event-id', payload)

    expect(fetchMock.mock.calls[0][0]).toBe(
      '/api/v1/events/event-id/agenda-items',
    )
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual(payload)
  })
})
