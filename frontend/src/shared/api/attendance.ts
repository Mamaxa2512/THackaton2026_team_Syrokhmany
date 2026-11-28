import type {
  AttendanceSummary,
  EventAttendeeRecord,
  EventDetail,
} from '@/entities/domain'
import { ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import {
  readMockDb,
  writeMockDb,
  type MockDatabase,
} from '@/shared/api/mock-db'
import { allPages, resolveEventId } from '@/shared/api/backend-events'

interface BackendAttendee {
  registrationId: string
  userId: string
  name: string | null
  status: EventAttendeeRecord['status']
  createdAt: string
  checkedInAt: string | null
}

export function parseQrPassCode(rawInput: string): string {
  const trimmed = rawInput.trim()
  if (!trimmed) return ''

  try {
    const url = new URL(trimmed)
    const token =
      url.searchParams.get('scan') ??
      url.searchParams.get('token') ??
      url.searchParams.get('code')
    if (token) return token.trim().toUpperCase()
  } catch {
    // Not a URL — treat as a direct pass code or registration ID
  }

  return trimmed.toUpperCase()
}

function buildAttendanceSummary(
  event: EventDetail,
  records: EventAttendeeRecord[],
): AttendanceSummary {
  const staffRecords = records.filter((r) => r.role === 'STAFF')
  const attendeeRecords = records.filter((r) => r.role === 'ATTENDEE')

  const staffCheckedIn = staffRecords.filter((r) => r.checkedInAt !== null).length
  const sampleCheckedAttendees = attendeeRecords.filter(
    (r) => r.checkedInAt !== null,
  ).length
  const attendeesRegistered = event.registeredCount ?? attendeeRecords.length

  // Combine aggregate event baseline with live mock list deltas so numbers stay realistic
  const baselineChecked = event.checkedInCount ?? sampleCheckedAttendees
  const attendeesCheckedIn = Math.min(
    attendeesRegistered,
    Math.max(sampleCheckedAttendees, baselineChecked),
  )

  return {
    eventId: event.id,
    eventSlug: event.slug,
    attendeesRegistered,
    attendeesCheckedIn,
    staffTotal: Math.max(event.team.length, staffRecords.length),
    staffCheckedIn,
    records: [...records].sort((a, b) => {
      // Staff first or recently checked-in first
      if (a.checkedInAt && !b.checkedInAt) return -1
      if (!a.checkedInAt && b.checkedInAt) return 1
      if (a.checkedInAt && b.checkedInAt) {
        return (
          new Date(b.checkedInAt).getTime() - new Date(a.checkedInAt).getTime()
        )
      }
      return a.name.localeCompare(b.name)
    }),
  }
}

function ensureAttendanceList(
  db: MockDatabase,
  event: EventDetail,
): EventAttendeeRecord[] {
  if (!db.attendance) {
    db.attendance = {}
  }
  if (!db.attendance[event.id]) {
    db.attendance[event.id] = event.team.map((member, index) => ({
      registrationId: `STF-${event.slug.slice(0, 4).toUpperCase()}-${index + 1}`,
      eventId: event.id,
      userId: member.userId,
      name: member.name,
      email: member.email,
      company: 'Deutsche Telekom',
      role: 'STAFF',
      roleLabel: member.roleLabel,
      status: member.checkedInAt ? 'ATTENDED' : 'CONFIRMED',
      passCode:
        member.passCode ??
        `STF-${event.slug.slice(0, 4).toUpperCase()}-${String(index + 1).padStart(3, '0')}`,
      createdAt: event.startAt,
      checkedInAt: member.checkedInAt ?? null,
    }))
  }
  return db.attendance[event.id]
}

export async function getEventAttendance(
  eventIdOrSlug: string,
): Promise<AttendanceSummary> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.id === eventIdOrSlug || e.slug === eventIdOrSlug,
    )
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const records = ensureAttendanceList(db, event)
    return buildAttendanceSummary(event, records)
  }

  const eventId = await resolveEventId(eventIdOrSlug)
  const attendees = await allPages<BackendAttendee>(
    `/events/${encodeURIComponent(eventId)}/registrations`,
  )
  const records: EventAttendeeRecord[] = attendees.map((attendee) => ({
    ...attendee,
    eventId,
    name: attendee.name ?? 'Attendee',
    role: 'ATTENDEE',
  }))
  return {
    eventId,
    eventSlug: eventIdOrSlug,
    attendeesRegistered: records.length,
    attendeesCheckedIn: records.filter((record) => record.checkedInAt !== null)
      .length,
    staffTotal: null,
    staffCheckedIn: null,
    records,
  }
}

export async function checkInParticipant(
  eventIdOrSlug: string,
  payload: { registrationId?: string; passCode?: string },
): Promise<{
  record: EventAttendeeRecord
  alreadyCheckedIn: boolean
  summary: AttendanceSummary
}> {
  if (USE_MOCK_API) {
    await mockDelay(140)
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.id === eventIdOrSlug || e.slug === eventIdOrSlug,
    )
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }

    const records = ensureAttendanceList(db, event)
    const normalizedCode = payload.passCode
      ? parseQrPassCode(payload.passCode)
      : ''

    const record = records.find(
      (r) =>
        (payload.registrationId && r.registrationId === payload.registrationId) ||
        (normalizedCode &&
          (r.passCode?.toUpperCase() === normalizedCode ||
            r.registrationId.toUpperCase() === normalizedCode)),
    )

    if (!record) {
      throw new ApiError(
        404,
        'PASS_NOT_FOUND',
        'QR pass not found for this event.',
      )
    }

    const alreadyCheckedIn = record.checkedInAt !== null
    if (!alreadyCheckedIn) {
      const nowIso = new Date().toISOString()
      record.checkedInAt = nowIso
      record.status = 'ATTENDED'

      if (record.role === 'ATTENDEE') {
        const attendeeCount =
          event.registeredCount ??
          records.filter((r) => r.role === 'ATTENDEE').length
        event.checkedInCount = Math.min(
          attendeeCount,
          (event.checkedInCount ?? 0) + 1,
        )
      } else {
        const teamMember = event.team.find((m) => m.userId === record.userId)
        if (teamMember) {
          teamMember.checkedInAt = nowIso
        }
        event.staffCheckedInCount = records.filter(
          (r) => r.role === 'STAFF' && r.checkedInAt !== null,
        ).length
      }

      if (db.currentUser && record.userId === db.currentUser.id) {
        event.myCheckedInAt = nowIso
      }
      writeMockDb(db)
    }

    return {
      record: { ...record },
      alreadyCheckedIn,
      summary: buildAttendanceSummary(event, records),
    }
  }

  throw new ApiError(
    501,
    'ATTENDANCE_CHECK_IN_UNAVAILABLE',
    'The backend can list attendees but does not support QR check-in yet.',
  )
}

export async function undoCheckInParticipant(
  eventIdOrSlug: string,
  registrationId: string,
): Promise<AttendanceSummary> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find(
      (e) => e.id === eventIdOrSlug || e.slug === eventIdOrSlug,
    )
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }

    const records = ensureAttendanceList(db, event)
    const record = records.find((r) => r.registrationId === registrationId)
    if (!record) {
      throw new ApiError(404, 'PASS_NOT_FOUND', 'Record not found.')
    }

    if (record.checkedInAt !== null) {
      record.checkedInAt = null
      record.status = 'CONFIRMED'

      if (record.role === 'ATTENDEE') {
        event.checkedInCount = Math.max(0, (event.checkedInCount ?? 1) - 1)
      } else {
        const teamMember = event.team.find((m) => m.userId === record.userId)
        if (teamMember) {
          teamMember.checkedInAt = null
        }
        event.staffCheckedInCount = records.filter(
          (r) => r.role === 'STAFF' && r.checkedInAt !== null,
        ).length
      }

      if (db.currentUser && record.userId === db.currentUser.id) {
        event.myCheckedInAt = null
      }
      writeMockDb(db)
    }

    return buildAttendanceSummary(event, records)
  }

  throw new ApiError(
    501,
    'ATTENDANCE_CHECK_IN_UNAVAILABLE',
    'The backend does not support changing check-in status yet.',
  )
}
