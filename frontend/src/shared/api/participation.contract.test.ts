import {
  answerEventQuestion,
  createEventQuestion,
  getMyEventExpectation,
  listEventQuestionsForManager,
  listMyEventQuestions,
  setMyEventExpectation,
} from '@/shared/api/participation'
import { ApiError } from '@/shared/api/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/shared/api/config', () => ({
  USE_MOCK_API: false,
  mockDelay: async () => {},
}))

vi.mock('@/shared/api/backend-events', () => ({
  resolveEventId: vi.fn(async () => 'event-id'),
}))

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
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('participation API contract mapping', () => {
  it('lists only the current attendee questions for an event', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }))

    await expect(listMyEventQuestions('summit')).resolves.toEqual([])
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/events/event-id/questions/me',
    )
  })

  it('submits a trimmed private event question', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        id: 'question-id',
        eventId: 'event-id',
        question: 'Where is the entrance?',
        answer: null,
        createdAt: '2026-11-29T12:00:00Z',
        answeredAt: null,
      }, 201),
    )

    await createEventQuestion('summit', '  Where is the entrance?  ')

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/events/event-id/questions',
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('POST')
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      question: 'Where is the entrance?',
    })
  })

  it('lists and answers organizer questions using the event-scoped endpoints', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [], total: 0 }))
    await listEventQuestionsForManager('summit')
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/events/event-id/questions',
    )

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        id: 'question-id',
        eventId: 'event-id',
        userId: 'user-id',
        userName: 'Ada',
        question: 'Where is the entrance?',
        answer: 'At the west entrance.',
        createdAt: '2026-11-29T12:00:00Z',
        answeredAt: '2026-11-29T12:05:00Z',
      }),
    )
    await answerEventQuestion('summit', 'question-id', '  At the west entrance.  ')

    expect(String(fetchMock.mock.calls[1]?.[0])).toBe(
      '/api/v1/events/event-id/questions/question-id',
    )
    expect(fetchMock.mock.calls[1]?.[1]?.method).toBe('PATCH')
    expect(JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body))).toEqual({
      answer: 'At the west entrance.',
    })
  })

  it('treats a missing expectation as an empty personal record', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ error: { code: 'expectation_not_found', message: 'Not found' } }, 404),
    )

    await expect(getMyEventExpectation('summit')).resolves.toBeNull()
    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/events/event-id/expectations/me',
    )
  })

  it('creates or replaces a personal expectation with PUT', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        id: 'expectation-id',
        eventId: 'event-id',
        expectation: 'Meet product designers.',
        createdAt: '2026-11-29T12:00:00Z',
        updatedAt: '2026-11-29T12:00:00Z',
      }, 201),
    )

    await setMyEventExpectation('summit', '  Meet product designers.  ')

    expect(String(fetchMock.mock.calls[0]?.[0])).toBe(
      '/api/v1/events/event-id/expectations/me',
    )
    expect(fetchMock.mock.calls[0]?.[1]?.method).toBe('PUT')
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      expectation: 'Meet product designers.',
    })
  })

  it('does not convert non-404 expectation errors into an empty record', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ error: { code: 'service_error', message: 'Unavailable' } }, 503),
    )

    await expect(getMyEventExpectation('summit')).rejects.toBeInstanceOf(ApiError)
  })
})
