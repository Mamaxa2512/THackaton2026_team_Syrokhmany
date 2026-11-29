import type {
  EventExpectationRecord,
  EventQuestionManagerRecord,
  EventQuestionRecord,
} from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'
import { resolveEventId } from '@/shared/api/backend-events'

interface EventQuestionList {
  items: EventQuestionRecord[]
  total: number
}

interface EventQuestionManagerList {
  items: EventQuestionManagerRecord[]
  total: number
}

interface EventExpectationWrite {
  expectation: string
}

function getMockEvent(eventSlugOrId: string) {
  const event = readMockDb().events.find(
    (item) => item.slug === eventSlugOrId || item.id === eventSlugOrId,
  )
  if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
  return event
}

export async function listMyEventQuestions(
  eventSlugOrId: string,
): Promise<EventQuestionRecord[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    return (db.questions ?? [])
      .filter(
        (question) =>
          question.eventId === event.id &&
          question.userId === db.currentUser?.id,
      )
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  const eventId = await resolveEventId(eventSlugOrId)
  const response = await apiRequest<EventQuestionList>(
    `/events/${encodeURIComponent(eventId)}/questions/me`,
  )
  return response.items
}

export async function createEventQuestion(
  eventSlugOrId: string,
  question: string,
): Promise<EventQuestionRecord> {
  const normalized = question.trim()
  if (!normalized) {
    throw new ApiError(422, 'QUESTION_REQUIRED', 'Enter a question first.')
  }

  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    if (!event.isRegistered) {
      throw new ApiError(
        403,
        'REGISTRATION_REQUIRED',
        'Register for this event before asking a question.',
      )
    }
    const record: EventQuestionManagerRecord = {
      id: `question-${Date.now()}`,
      eventId: event.id,
      userId: db.currentUser?.id ?? 'user-me',
      userName: db.currentUser?.name ?? null,
      question: normalized,
      answer: null,
      createdAt: new Date().toISOString(),
      answeredAt: null,
    }
    db.questions = [...(db.questions ?? []), record]
    writeMockDb(db)
    return record
  }

  const eventId = await resolveEventId(eventSlugOrId)
  return apiRequest<EventQuestionRecord>(
    `/events/${encodeURIComponent(eventId)}/questions`,
    {
      method: 'POST',
      body: { question: normalized },
    },
  )
}

export async function listEventQuestionsForManager(
  eventSlugOrId: string,
): Promise<EventQuestionManagerRecord[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    if (event.role !== 'ORGANIZER') {
      throw new ApiError(403, 'FORBIDDEN', 'Organizer access is required.')
    }
    return (db.questions ?? [])
      .filter((question) => question.eventId === event.id)
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  }

  const eventId = await resolveEventId(eventSlugOrId)
  const response = await apiRequest<EventQuestionManagerList>(
    `/events/${encodeURIComponent(eventId)}/questions`,
  )
  return response.items
}

export async function answerEventQuestion(
  eventSlugOrId: string,
  questionId: string,
  answer: string,
): Promise<EventQuestionManagerRecord> {
  const normalized = answer.trim()
  if (!normalized) {
    throw new ApiError(422, 'ANSWER_REQUIRED', 'Enter a reply first.')
  }

  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    if (event.role !== 'ORGANIZER') {
      throw new ApiError(403, 'FORBIDDEN', 'Organizer access is required.')
    }
    const question = (db.questions ?? []).find(
      (item) => item.eventId === event.id && item.id === questionId,
    )
    if (!question) {
      throw new ApiError(404, 'QUESTION_NOT_FOUND', 'Question not found.')
    }
    const updated: EventQuestionManagerRecord = {
      ...question,
      answer: normalized,
      answeredAt: new Date().toISOString(),
    }
    db.questions = (db.questions ?? []).map((item) =>
      item.id === questionId ? updated : item,
    )
    writeMockDb(db)
    return updated
  }

  const eventId = await resolveEventId(eventSlugOrId)
  return apiRequest<EventQuestionManagerRecord>(
    `/events/${encodeURIComponent(eventId)}/questions/${encodeURIComponent(questionId)}`,
    {
      method: 'PATCH',
      body: { answer: normalized },
    },
  )
}

export async function getMyEventExpectation(
  eventSlugOrId: string,
): Promise<EventExpectationRecord | null> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    return (
      (db.expectations ?? []).find(
        (item) =>
          item.eventId === event.id &&
          item.userId === (db.currentUser?.id ?? 'user-me'),
      ) ?? null
    )
  }

  const eventId = await resolveEventId(eventSlugOrId)
  try {
    return await apiRequest<EventExpectationRecord>(
      `/events/${encodeURIComponent(eventId)}/expectations/me`,
    )
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

export async function setMyEventExpectation(
  eventSlugOrId: string,
  expectation: string,
): Promise<EventExpectationRecord> {
  const normalized = expectation.trim()
  if (!normalized) {
    throw new ApiError(422, 'EXPECTATION_REQUIRED', 'Enter your expectation first.')
  }

  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = getMockEvent(eventSlugOrId)
    const userId = db.currentUser?.id ?? 'user-me'
    const existing = (db.expectations ?? []).find(
      (item) => item.eventId === event.id && item.userId === userId,
    )
    const now = new Date().toISOString()
    const record: EventExpectationRecord & { userId: string } = {
      id: existing?.id ?? `expectation-${Date.now()}`,
      eventId: event.id,
      userId,
      expectation: normalized,
      createdAt: existing?.createdAt ?? now,
      updatedAt: now,
    }
    db.expectations = [
      ...(db.expectations ?? []).filter(
        (item) => !(item.eventId === event.id && item.userId === userId),
      ),
      record,
    ]
    writeMockDb(db)
    return record
  }

  const eventId = await resolveEventId(eventSlugOrId)
  return apiRequest<EventExpectationRecord>(
    `/events/${encodeURIComponent(eventId)}/expectations/me`,
    {
      method: 'PUT',
      body: { expectation: normalized } satisfies EventExpectationWrite,
    },
  )
}
