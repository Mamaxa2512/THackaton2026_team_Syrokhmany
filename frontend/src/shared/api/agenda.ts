import type {
  AgendaItem,
  AgendaItemType,
  Language,
  Speaker,
  SpeakerRole,
  SessionFormat,
  SessionStatus,
  TimeSlot,
} from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { allPages } from '@/shared/api/backend-events'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'

export interface AgendaItemCreatePayload {
  title: string
  type: AgendaItemType
  order: number
  timeSlot: TimeSlot
  session?: {
    description?: string
    format: SessionFormat
    status: SessionStatus
    language: Language
  }
}

export interface SpeakerAssignmentPayload {
  name: string
  email: string
}

export interface SpeakerAssignmentResult {
  speaker: Speaker
  role: SpeakerRole
}

function mockSpeakerId(email: string): string {
  let first = 2166136261
  let second = 2654435769
  for (const character of email.trim().toLowerCase()) {
    const code = character.codePointAt(0) ?? 0
    first = Math.imul(first ^ code, 16777619)
    second = Math.imul(second ^ code, 2246822519)
  }
  return `mock-speaker-${(first >>> 0).toString(16)}-${(second >>> 0).toString(16)}`
}

export async function listEventSpeeches(eventId: string): Promise<AgendaItem[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const event = readMockDb().events.find((item) => item.id === eventId)
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    return event.agenda
      .filter(
        (item) =>
          item.format === 'TALK' || (item.speakers?.length ?? 0) > 0,
      )
      .sort(
        (a, b) =>
          new Date(a.timeSlot.startAt).getTime() -
            new Date(b.timeSlot.startAt).getTime() ||
          a.order - b.order,
      )
  }

  return allPages<AgendaItem>(
    `/events/${encodeURIComponent(eventId)}/speeches`,
  )
}

export async function listManagedAgenda(eventId: string): Promise<AgendaItem[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const event = readMockDb().events.find((item) => item.id === eventId)
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    return [...event.agenda].sort(
      (a, b) =>
        new Date(a.timeSlot.startAt).getTime() -
          new Date(b.timeSlot.startAt).getTime() ||
        a.order - b.order,
    )
  }

  return allPages<AgendaItem>(
    `/events/${encodeURIComponent(eventId)}/agenda-items`,
  )
}

export async function createAgendaItem(
  eventId: string,
  payload: AgendaItemCreatePayload,
): Promise<AgendaItem> {
  if (USE_MOCK_API) {
    await mockDelay(180)
    const db = readMockDb()
    const event = db.events.find((item) => item.id === eventId)
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    if (event.status === 'CANCELLED') {
      throw new ApiError(409, 'EVENT_CANCELLED', 'Cancelled events cannot be edited.')
    }

    const item: AgendaItem = {
      id: `agenda-${Date.now()}`,
      title: payload.title.trim(),
      type: payload.type,
      order: payload.order,
      timeSlot: payload.timeSlot,
      speakers: [],
      ...(payload.session
        ? {
            description: payload.session.description ?? null,
            format: payload.session.format,
            status: payload.session.status,
            language: payload.session.language,
          }
        : {}),
    }
    event.agenda = [...event.agenda, item].sort(
      (a, b) =>
        new Date(a.timeSlot.startAt).getTime() -
          new Date(b.timeSlot.startAt).getTime() ||
        a.order - b.order,
    )
    writeMockDb(db)
    return item
  }

  return apiRequest<AgendaItem>(
    `/events/${encodeURIComponent(eventId)}/agenda-items`,
    {
      method: 'POST',
      body: payload,
    },
  )
}

export async function updateAgendaSessionSpeech(
  sessionId: string,
  speechText: string | null,
): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((item) =>
      item.agenda.some((agendaItem) => agendaItem.id === sessionId),
    )
    if (!event) throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    if (event.status === 'CANCELLED') {
      throw new ApiError(409, 'EVENT_CANCELLED', 'Cancelled events cannot be edited.')
    }
    if (event.role !== 'ORGANIZER') {
      throw new ApiError(403, 'EVENT_ACCESS_DENIED', 'Only organizers can edit speech text.')
    }
    const item = event.agenda.find((agendaItem) => agendaItem.id === sessionId)
    if (!item || item.format === undefined) {
      throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    }
    item.speechText = speechText
    writeMockDb(db)
    return
  }

  await apiRequest<AgendaItem>(
    `/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: 'PATCH',
      body: { speechText },
    },
  )
}

export async function assignSpeakerToSession(
  sessionId: string,
  payload: SpeakerAssignmentPayload,
): Promise<SpeakerAssignmentResult> {
  if (USE_MOCK_API) {
    await mockDelay(150)
    const db = readMockDb()
    const event = db.events.find((item) =>
      item.agenda.some((agendaItem) => agendaItem.id === sessionId),
    )
    if (!event) throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    if (event.status === 'CANCELLED') {
      throw new ApiError(409, 'EVENT_CANCELLED', 'Cancelled events cannot be edited.')
    }
    if (event.role !== 'ORGANIZER') {
      throw new ApiError(403, 'EVENT_ACCESS_DENIED', 'Only organizers can assign speakers.')
    }

    const item = event.agenda.find((agendaItem) => agendaItem.id === sessionId)
    if (!item || item.format === undefined) {
      throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    }

    const email = payload.email.trim().toLowerCase()
    const id = mockSpeakerId(email)
    const existingSpeaker = db.events
      .flatMap((eventItem) => eventItem.agenda)
      .flatMap((agendaItem) => agendaItem.speakers ?? [])
      .find((assignment) => assignment.speaker.id === id)?.speaker
    const speaker =
      existingSpeaker ??
      ({
        id,
        name: payload.name.trim(),
        bio: null,
        company: null,
        links: null,
      } satisfies Speaker)
    const assignment = item.speakers?.find(
      (row) => row.speaker.id === speaker.id,
    )
    if (assignment) {
      assignment.role = 'SPEAKER'
    } else {
      item.speakers = [
        ...(item.speakers ?? []),
        { speaker, role: 'SPEAKER' },
      ]
    }
    writeMockDb(db)
    return { speaker, role: 'SPEAKER' }
  }

  return apiRequest<SpeakerAssignmentResult>(
    `/sessions/${encodeURIComponent(sessionId)}/speakers`,
    {
      method: 'POST',
      body: { ...payload, role: 'SPEAKER' },
    },
  )
}

export async function detachSpeakerFromSession(
  sessionId: string,
  speakerId: string,
): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((item) =>
      item.agenda.some((agendaItem) => agendaItem.id === sessionId),
    )
    if (!event) throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    if (event.status === 'CANCELLED') {
      throw new ApiError(409, 'EVENT_CANCELLED', 'Cancelled events cannot be edited.')
    }
    if (event.role !== 'ORGANIZER') {
      throw new ApiError(403, 'EVENT_ACCESS_DENIED', 'Only organizers can remove speakers.')
    }

    const item = event.agenda.find((agendaItem) => agendaItem.id === sessionId)
    if (!item || item.format === undefined) {
      throw new ApiError(404, 'SESSION_NOT_FOUND', 'Session not found.')
    }
    item.speakers = (item.speakers ?? []).filter(
      (assignment) => assignment.speaker.id !== speakerId,
    )
    writeMockDb(db)
    return
  }

  await apiRequest<void>(
    `/sessions/${encodeURIComponent(sessionId)}/speakers/${encodeURIComponent(speakerId)}`,
    { method: 'DELETE' },
  )
}
