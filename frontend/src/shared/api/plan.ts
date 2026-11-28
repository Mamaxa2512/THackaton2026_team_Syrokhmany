import type {
  AgendaItem,
  EventUpdateChannelPrefs,
  EventUpdateMessage,
  UpdateChannelKey,
} from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'

export function doSessionsOverlap(a: AgendaItem, b: AgendaItem): boolean {
  if (a.id === b.id) return false
  const aStart = new Date(a.timeSlot.startAt).getTime()
  const aEnd = new Date(a.timeSlot.endAt).getTime()
  const bStart = new Date(b.timeSlot.startAt).getTime()
  const bEnd = new Date(b.timeSlot.endAt).getTime()
  return aStart < bEnd && bStart < aEnd
}

export async function toggleAgendaSelection(
  eventSlugOrId: string,
  agendaItemId: string,
): Promise<string[]> {
  if (USE_MOCK_API) {
    await mockDelay(80)
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.slug === eventSlugOrId || e.id === eventSlugOrId,
    )
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }

    const target = event.agenda.find((item) => item.id === agendaItemId)
    if (!target) {
      throw new ApiError(404, 'AGENDA_ITEM_NOT_FOUND', 'Session not found.')
    }

    const selected = new Set(event.selectedAgendaItemIds)
    if (selected.has(agendaItemId)) {
      selected.delete(agendaItemId)
    } else {
      // Prototype rule 5.8: selecting a dimmed overlapping session automatically deselects the conflicting one
      for (const existingId of [...selected]) {
        const existingItem = event.agenda.find((i) => i.id === existingId)
        if (existingItem && doSessionsOverlap(existingItem, target)) {
          selected.delete(existingId)
        }
      }
      selected.add(agendaItemId)
    }

    event.selectedAgendaItemIds = [...selected]
    writeMockDb(db)
    return event.selectedAgendaItemIds
  }

  return apiRequest<string[]>(
    `/users/me/agenda-selections/${encodeURIComponent(agendaItemId)}`,
    { method: 'PUT' },
  )
}

export interface EventUpdatesResponse {
  preferences: EventUpdateChannelPrefs
  messages: EventUpdateMessage[]
}

const DEFAULT_PREFS: EventUpdateChannelPrefs = {
  scheduleChanges: true,
  reminders: true,
  announcements: true,
  partnersOffers: false,
}

export async function getEventUpdates(
  eventSlugOrId: string,
): Promise<EventUpdatesResponse> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.slug === eventSlugOrId || e.id === eventSlugOrId,
    )
    const eventId = event?.id ?? eventSlugOrId
    const preferences = db.updatePrefs[eventId] ?? { ...DEFAULT_PREFS }
    const messages = db.updates
      .filter((u) => u.eventId === eventId)
      .sort(
        (a, b) => new Date(b.sentAt).getTime() - new Date(a.sentAt).getTime(),
      )
    return { preferences, messages }
  }

  return apiRequest<EventUpdatesResponse>(
    `/events/${encodeURIComponent(eventSlugOrId)}/updates`,
  )
}

export async function updateEventChannelPreference(
  eventSlugOrId: string,
  channel: UpdateChannelKey,
  enabled: boolean,
): Promise<EventUpdateChannelPrefs> {
  if (USE_MOCK_API) {
    await mockDelay(80)
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.slug === eventSlugOrId || e.id === eventSlugOrId,
    )
    const eventId = event?.id ?? eventSlugOrId
    const current = db.updatePrefs[eventId] ?? { ...DEFAULT_PREFS }
    const next: EventUpdateChannelPrefs = {
      ...current,
      [channel]: enabled,
    }
    db.updatePrefs[eventId] = next
    writeMockDb(db)
    return next
  }

  return apiRequest<EventUpdateChannelPrefs>(
    `/events/${encodeURIComponent(eventSlugOrId)}/update-preferences`,
    {
      method: 'PATCH',
      body: { [channel]: enabled },
    },
  )
}
