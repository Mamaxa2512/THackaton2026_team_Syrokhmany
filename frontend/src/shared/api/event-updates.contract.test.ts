import { getCurrentUser } from '@/shared/api/auth'
import { sendEventNotification } from '@/shared/api/events'
import { getEventUpdates, updateEventChannelPreference } from '@/shared/api/plan'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/auth', () => ({
  getCurrentUser: vi.fn(),
}))

const fetchMock = vi.fn<typeof fetch>()
const eventId = '123e4567-e89b-12d3-a456-426614174000'

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  vi.mocked(getCurrentUser).mockResolvedValue(null)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('event updates API contract', () => {
  it('loads the public feed and maps announcement channels', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          items: [
            {
              id: 'update-id',
              eventId,
              channel: 'ANNOUNCEMENT',
              title: 'Announcement',
              body: 'Room change',
              sentAt: '2026-11-29T12:00:00Z',
            },
          ],
          total: 1,
          limit: 50,
          offset: 0,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await expect(getEventUpdates(eventId)).resolves.toMatchObject({
      preferences: {
        scheduleChanges: true,
        reminders: true,
        announcements: true,
        partnersOffers: false,
      },
      messages: [
        {
          id: 'update-id',
          eventId,
          channel: 'announcements',
          body: 'Room change',
        },
      ],
    })

    expect(fetchMock.mock.calls[0]?.[0]).toBe(
      `/api/v1/events/${eventId}/notifications?limit=50&offset=0`,
    )
  })

  it('updates per-event channel preferences through PATCH', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          eventId,
          scheduleChanges: true,
          reminders: false,
          announcements: true,
          partnersOffers: false,
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await expect(
      updateEventChannelPreference(eventId, 'reminders', false),
    ).resolves.toMatchObject({ reminders: false })

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe(`/api/v1/events/${eventId}/notification-preferences`)
    expect(options?.method).toBe('PATCH')
    expect(JSON.parse(String(options?.body))).toEqual({ reminders: false })
  })

  it('posts broadcasts with audience and channel choices', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          recipientCount: 12,
        }),
        { status: 202, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await expect(
      sendEventNotification(eventId, {
        audience: 'SESSION_PLANS',
        email: true,
        webPush: false,
        message: 'Room change',
      }),
    ).resolves.toEqual({ recipientCount: 12 })

    const [url, options] = fetchMock.mock.calls[0] ?? []
    expect(url).toBe(`/api/v1/events/${eventId}/notifications`)
    expect(options?.method).toBe('POST')
    expect(JSON.parse(String(options?.body))).toEqual({
      audience: 'SESSION_PLANS',
      body: 'Room change',
      sendEmail: true,
      sendWebPush: false,
    })
  })
})
