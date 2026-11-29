import type { EventRole, EventTeamMember } from '@/entities/domain'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { ApiError, apiRequest } from '@/shared/api/client'
import { allPages } from '@/shared/api/backend-events'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'

export interface EventStaffMember {
  id: string
  eventId: string
  userId: string
  name: string | null
  email: string
  role: EventRole
  roleLabel: string | null
  since: string
  checkedInAt: string | null
}

export interface EventStaffCreatePayload {
  email: string
  role: EventRole
  roleLabel?: string
}

const DEFAULT_ROLE_LABELS: Record<EventRole, string> = {
  LEAD: 'Event lead',
  STAFF: 'Staff',
  VOLUNTEER: 'Volunteer',
  SPEAKER: 'Speaker',
}

function mockStaffMember(
  eventId: string,
  eventStartAt: string,
  member: EventTeamMember,
): EventStaffMember {
  return {
    id: member.id,
    eventId,
    userId: member.userId,
    name: member.name,
    email: member.email,
    role: member.role ?? (member.isOwner ? 'LEAD' : 'STAFF'),
    roleLabel: member.roleLabel,
    since: eventStartAt,
    checkedInAt: member.checkedInAt ?? null,
  }
}

export async function listEventStaff(eventId: string): Promise<EventStaffMember[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const event = readMockDb().events.find((item) => item.id === eventId)
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    return event.team.map((member) => mockStaffMember(eventId, event.startAt, member))
  }

  return allPages<EventStaffMember>(`/events/${encodeURIComponent(eventId)}/staff`)
}

export async function addEventStaff(
  eventId: string,
  payload: EventStaffCreatePayload,
): Promise<EventStaffMember> {
  if (USE_MOCK_API) {
    await mockDelay(150)
    const db = readMockDb()
    const event = db.events.find((item) => item.id === eventId)
    if (!event) throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')

    const email = payload.email.trim().toLowerCase()
    if (event.team.some((member) => member.email.toLowerCase() === email)) {
      throw new ApiError(409, 'ALREADY_EVENT_STAFF', 'This person is already on the team.')
    }

    const id = `staff-${Date.now()}`
    const name = email.split('@')[0] ?? email
    const roleLabel =
      payload.roleLabel?.trim() || DEFAULT_ROLE_LABELS[payload.role]
    const member: EventTeamMember = {
      id,
      userId: `user-${id}`,
      name,
      email,
      role: payload.role,
      roleLabel,
      isOwner: false,
      checkedInAt: null,
      passCode: id,
    }
    event.team.push(member)

    const attendance = db.attendance[eventId]
    if (attendance) {
      attendance.push({
        registrationId: id,
        eventId,
        userId: member.userId,
        name,
        email,
        company: null,
        role: 'STAFF',
        roleLabel,
        status: 'CONFIRMED',
        passCode: id,
        createdAt: new Date().toISOString(),
        checkedInAt: null,
      })
    }

    writeMockDb(db)
    return mockStaffMember(eventId, event.startAt, member)
  }

  return apiRequest<EventStaffMember>(
    `/events/${encodeURIComponent(eventId)}/staff`,
    {
      method: 'POST',
      body: payload,
    },
  )
}
