import type {
  AttendanceSummary,
  EventAttendeeRecord,
  EventDetail,
} from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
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
  email: string
  passCode: string
  status: EventAttendeeRecord['status']
  createdAt: string
  checkedInAt: string | null
}

interface BackendCheckInResult {
  record: BackendAttendee
  alreadyCheckedIn: boolean
}

interface BackendEventStaff {
  id: string
  userId: string
  name: string | null
  email: string
  role: string
  roleLabel: string | null
  since: string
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
  const [attendees, staff] = await Promise.all([
    allPages<BackendAttendee>(
      `/events/${encodeURIComponent(eventId)}/registrations`,
    ),
    allPages<BackendEventStaff>(`/events/${encodeURIComponent(eventId)}/staff`),
  ])
  const records: EventAttendeeRecord[] = [
    ...attendees.map((attendee) => ({
      ...attendee,
      eventId,
      name: attendee.name ?? 'Attendee',
      role: 'ATTENDEE' as const,
    })),
    ...staff.map((member) => ({
      registrationId: member.id,
      eventId,
      userId: member.userId,
      name: member.name ?? 'Staff member',
      email: member.email,
      role: 'STAFF' as const,
      roleLabel: member.roleLabel ?? member.role,
      status: member.checkedInAt ? 'ATTENDED' as const : 'CONFIRMED' as const,
      passCode: member.id,
      createdAt: member.since,
      checkedInAt: member.checkedInAt,
    })),
  ]
  return {
    eventId,
    eventSlug: eventIdOrSlug,
    attendeesRegistered: attendees.length,
    attendeesCheckedIn: attendees.filter((record) => record.checkedInAt !== null)
      .length,
    staffTotal: staff.length,
    staffCheckedIn: staff.filter((member) => member.checkedInAt !== null).length,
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

  const eventId = await resolveEventId(eventIdOrSlug)
  const result = await apiRequest<BackendCheckInResult>(
    `/events/${encodeURIComponent(eventId)}/check-in`,
    {
      method: 'POST',
      body: {
        registrationId: payload.registrationId,
        passCode: payload.passCode
          ? parseQrPassCode(payload.passCode)
          : undefined,
      },
    },
  )
  const record: EventAttendeeRecord = {
    ...result.record,
    eventId,
    name: result.record.name ?? 'Attendee',
    role: 'ATTENDEE',
  }
  return {
    record,
    alreadyCheckedIn: result.alreadyCheckedIn,
    summary: await getEventAttendance(eventIdOrSlug),
  }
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

  const eventId = await resolveEventId(eventIdOrSlug)
  await apiRequest<void>(
    `/events/${encodeURIComponent(eventId)}/registrations/${encodeURIComponent(registrationId)}/check-in`,
    { method: 'DELETE' },
  )
  return getEventAttendance(eventIdOrSlug)
}

export async function setEventStaffPresence(
  eventIdOrSlug: string,
  userId: string,
  checkedIn: boolean,
): Promise<AttendanceSummary> {
  if (USE_MOCK_API) {
    const db = readMockDb()
    const event = db.events.find(
      (item) => item.id === eventIdOrSlug || item.slug === eventIdOrSlug,
    )
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    const staffRecord = ensureAttendanceList(db, event).find(
      (record) => record.role === 'STAFF' && record.userId === userId,
    )
    if (!staffRecord) {
      throw new ApiError(404, 'STAFF_NOT_FOUND', 'Staff record not found.')
    }
    if (checkedIn) {
      await checkInParticipant(eventIdOrSlug, {
        registrationId: staffRecord.registrationId,
      })
    } else {
      await undoCheckInParticipant(eventIdOrSlug, staffRecord.registrationId)
    }
    return getEventAttendance(eventIdOrSlug)
  }

  const eventId = await resolveEventId(eventIdOrSlug)
  await apiRequest<BackendEventStaff>(
    `/events/${encodeURIComponent(eventId)}/staff/${encodeURIComponent(userId)}`,
    {
      method: 'PATCH',
      body: { checkedIn },
    },
  )
  return getEventAttendance(eventIdOrSlug)
}

export async function setMyEventStaffPresence(
  eventIdOrSlug: string,
  checkedIn: boolean,
): Promise<AttendanceSummary> {
  if (USE_MOCK_API) {
    const db = readMockDb()
    const event = db.events.find(
      (item) => item.id === eventIdOrSlug || item.slug === eventIdOrSlug,
    )
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    if (!db.currentUser) {
      throw new ApiError(401, 'UNAUTHENTICATED', 'Sign in to check in as staff.')
    }
    const staffRecord = ensureAttendanceList(db, event).find(
      (record) => record.role === 'STAFF' && record.userId === db.currentUser?.id,
    )
    if (!staffRecord) {
      throw new ApiError(404, 'STAFF_NOT_FOUND', 'Staff record not found.')
    }
    if (checkedIn) {
      await checkInParticipant(eventIdOrSlug, {
        registrationId: staffRecord.registrationId,
      })
    } else {
      await undoCheckInParticipant(eventIdOrSlug, staffRecord.registrationId)
    }
    return getEventAttendance(eventIdOrSlug)
  }

  const eventId = await resolveEventId(eventIdOrSlug)
  await apiRequest<BackendEventStaff>(
    `/events/${encodeURIComponent(eventId)}/staff/me/check-in`,
    { method: checkedIn ? 'PUT' : 'DELETE' },
  )
  return getEventAttendance(eventIdOrSlug)
}
