import { resolveEventId } from '@/shared/api/backend-events'
import {
  getEventUpdates,
  updateEventChannelPreference,
} from '@/shared/api/plan'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/backend-events', async (importOriginal) => {
  const actual =
    await importOriginal<typeof import('@/shared/api/backend-events')>()
  return {
    ...actual,
    getBackendEvent: vi.fn(),
    resolveEventId: vi.fn(),
  }
})

const eventId = '22222222-2222-4222-8222-222222222222'
const eventSlug = 'sample-event'

const fetchMock = vi.fn<typeof fetch>()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  window.localStorage.clear()
  vi.mocked(resolveEventId).mockReset()
  vi.mocked(resolveEventId).mockResolvedValue(eventId)
})

afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

describe('event update feed contract', () => {
  it('maps announcements and merges stored preferences', async () => {
    const saved = await updateEventChannelPreference(
      eventSlug,
      'partnersOffers',
      true,
    )

    expect(saved).toEqual({
      scheduleChanges: true,
      reminders: true,
      announcements: true,
      partnersOffers: true,
    })
    expect(fetchMock).not.toHaveBeenCalled()

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        items: [
          {
            id: 'notification-1',
            eventId,
            channel: 'ANNOUNCEMENT',
            title: null,
            body: 'Doors open early',
            sentAt: '2026-11-28T10:00:00Z',
          },
          {
            id: 'notification-2',
            eventId,
            channel: 'ANNOUNCEMENT',
            title: 'Room change',
            body: 'Lab 3 instead of Lab 1',
            sentAt: '2026-11-28T09:00:00Z',
          },
        ],
        total: 2,
        limit: 50,
        offset: 0,
      }),
    )

    const result = await getEventUpdates(eventSlug)

    expect(resolveEventId).toHaveBeenCalledWith(eventSlug)
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      `/api/v1/events/${eventId}/notifications?limit=50`,
    )
    expect(result.preferences).toEqual({
      scheduleChanges: true,
      reminders: true,
      announcements: true,
      partnersOffers: true,
    })
    expect(result.messages).toEqual([
      {
        id: 'notification-1',
        eventId,
        channel: 'announcements',
        title: 'Event update',
        body: 'Doors open early',
        sentAt: '2026-11-28T10:00:00Z',
      },
      {
        id: 'notification-2',
        eventId,
        channel: 'announcements',
        title: 'Room change',
        body: 'Lab 3 instead of Lab 1',
        sentAt: '2026-11-28T09:00:00Z',
      },
    ])
  })

  it('persists channel preferences locally without a backend request', async () => {
    await updateEventChannelPreference(eventSlug, 'announcements', false)
    const preferences = await updateEventChannelPreference(
      eventSlug,
      'reminders',
      false,
    )

    expect(preferences).toEqual({
      scheduleChanges: true,
      reminders: false,
      announcements: false,
      partnersOffers: false,
    })
    expect(fetchMock).not.toHaveBeenCalled()

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ items: [], total: 0, limit: 50, offset: 0 }),
    )
    const result = await getEventUpdates(eventSlug)

    expect(result.messages).toEqual([])
    expect(result.preferences).toEqual(preferences)
  })
})
