import type {
  EventDetail,
  EventFeedbackPayload,
  EventFeedbackRecord,
  EventStatus,
  EventTeamMember,
  EventType,
  EventVisibility,
  StaffTask,
  TaskPriority,
  TaskStatus,
  TaskStickerColor,
  UserEventItem,
  VenueRating,
} from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb, type MockDatabase } from '@/shared/api/mock-db'
import { allPages, getBackendEvent, listBackendEvents, resolveEventId } from '@/shared/api/backend-events'
import { getUserTimezone } from '@/shared/lib/date'

export interface EventWritePayload {
  organizerId?: string
  title: string
  type: EventType
  description: string
  startAt: string
  endAt: string
  venueName: string
  venueAddress: string
  status?: EventStatus
  capacity?: number
}

export interface TaskCreatePayload {
  title: string
  assigneeId: string | null
  dueAt: string | null
  priority?: TaskPriority
  description?: string
}

export interface TaskUpdatePayload {
  title?: string
  status?: TaskStatus
  assigneeId?: string | null
  dueAt?: string | null
}

export interface SendNotificationPayload {
  audience: 'ALL_REGISTERED' | 'SESSION_PLANS'
  email: boolean
  webPush: boolean
  message: string
}

interface BackendEventNotification {
  id: string
  sentAt: string
  recipientCount: number
}

interface BackendFeedbackSessionRating {
  agendaItemId: string
  rating: number
}

interface BackendEventFeedback {
  id: string
  eventId: string
  userId: string
  overallRating: number
  venueRating: number | null
  sessionRatings: BackendFeedbackSessionRating[]
  comment: string
  submittedAt: string
}

function toVenueRatingScore(rating: VenueRating | null): number | null {
  switch (rating) {
    case 'GOOD':
      return 5
    case 'OK':
      return 3
    case 'POOR':
      return 1
    default:
      return null
  }
}

function fromVenueRatingScore(score: number | null): VenueRating | null {
  if (score === null) return null
  if (score >= 4) return 'GOOD'
  if (score === 3) return 'OK'
  return 'POOR'
}

export interface EventStaffMember {
  id: string
  eventId: string
  userId: string
  name: string
  email: string
  roleLabel: string
  checkedInAt: string | null
}

export interface EventStaffList {
  items: EventStaffMember[]
  total: number
  checkedInCount: number
}

export interface EventStaffCreatePayload {
  email: string
  roleLabel: string
}

export interface EventStaffUpdatePayload {
  checkedIn?: boolean
  roleLabel?: string
}

function toEventTeamMember(member: EventStaffMember): EventTeamMember {
  return {
    id: member.id,
    userId: member.userId,
    name: member.name,
    email: member.email,
    roleLabel: member.roleLabel,
    isOwner: false,
    checkedInAt: member.checkedInAt,
  }
}

function toMockStaffMember(
  member: EventTeamMember,
  eventId: string,
): EventStaffMember {
  return {
    id: member.id,
    eventId,
    userId: member.userId,
    name: member.name,
    email: member.email,
    roleLabel: member.roleLabel,
    checkedInAt: member.checkedInAt ?? null,
  }
}

function syncMockAttendanceStaffRecord(
  db: MockDatabase,
  eventId: string,
  userId: string,
  checkedInAt: string | null,
): void {
  const record = db.attendance[eventId]?.find(
    (item) => item.role === 'STAFF' && item.userId === userId,
  )
  if (!record) return
  record.checkedInAt = checkedInAt
  record.status = checkedInAt ? 'ATTENDED' : 'CONFIRMED'
}

function slugify(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)/g, '')
}

interface BackendVenue {
  id: string
  name: string
  address: string
}

async function resolveVenueId(
  name: string | undefined,
  address: string | undefined,
): Promise<string | null> {
  const normalizedName = name?.trim()
  const normalizedAddress = address?.trim()
  if (!normalizedName || !normalizedAddress) return null

  const venues = await allPages<BackendVenue>('/venues')
  const existing = venues.find(
    (venue) =>
      venue.name.toLocaleLowerCase() === normalizedName.toLocaleLowerCase() &&
      venue.address.toLocaleLowerCase() === normalizedAddress.toLocaleLowerCase(),
  )
  if (existing) return existing.id

  const created = await apiRequest<BackendVenue>('/venues', {
    method: 'POST',
    body: { name: normalizedName, address: normalizedAddress },
  })
  return created.id
}

export async function listMyEvents(): Promise<UserEventItem[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    return db.events.map((event) => ({
      ...event,
      feedbackSubmitted: db.feedbacks.some((f) => f.eventId === event.id),
    }))
  }

  return listBackendEvents()
}

export async function getEventBySlug(slug: string): Promise<EventDetail> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const found = db.events.find(
      (event) => event.slug === slug || event.id === slug,
    )
    if (!found) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', `Event "${slug}" not found.`)
    }
    return {
      ...found,
      feedbackSubmitted: db.feedbacks.some((f) => f.eventId === found.id),
    }
  }

  return getBackendEvent(slug)
}

export async function createEvent(
  payload: EventWritePayload,
): Promise<EventDetail> {
  if (USE_MOCK_API) {
    await mockDelay(180)
    const db = readMockDb()
    const id = `evt-${Date.now()}`
    const baseSlug = slugify(payload.title) || `event-${Date.now()}`
    const slug = db.events.some((e) => e.slug === baseSlug)
      ? `${baseSlug}-${Math.floor(Math.random() * 900 + 100)}`
      : baseSlug

    const newEvent: EventDetail = {
      id,
      slug,
      title: payload.title.trim(),
      description: payload.description.trim(),
      type: payload.type,
      status: 'DRAFT',
      visibility: 'PRIVATE',
      startAt: payload.startAt,
      endAt: payload.endAt,
      timezone: getUserTimezone(),
      defaultLanguage: 'EN',
      registrationRequired: true,
      capacity: payload.capacity ?? 200,
      venue: {
        id: `venue-${Date.now()}`,
        name: payload.venueName.trim() || 'Telekom Campus, Bonn',
        address: payload.venueAddress.trim() || 'Friedrich-Ebert-Allee 140',
        city: payload.venueName.split(',').pop()?.trim() || 'Bonn',
      },
      role: 'ORGANIZER',
      isRegistered: true,
      feedbackSubmitted: false,
      registeredCount: 1,
      inPlansCount: 0,
      registrationId: `REG-${Date.now()}`,
      tracks: [
        { id: `${id}-t1`, name: 'Dev', color: '#E20074' },
        { id: `${id}-t2`, name: 'Business', color: '#141416' },
        { id: `${id}-t3`, name: 'Community', color: '#8E8E93' },
      ],
      agenda: [],
      perks: [],
      selectedAgendaItemIds: [],
      team: [
        {
          id: `tm-${Date.now()}`,
          userId: db.currentUser?.id ?? 'user-me',
          name: 'You',
          email: db.currentUser?.email ?? 'name@telekom.com',
          roleLabel: 'Owner',
          isOwner: true,
        },
      ],
    }

    db.events = [newEvent, ...db.events]

    // Rule from prototype-spec 7.6: automatically create notes folder for every joined/created event
    db.noteFolders = [
      {
        id: `folder-${id}`,
        eventId: id,
        eventSlug: slug,
        name: newEvent.title,
        createdAt: new Date().toISOString(),
        noteCount: 0,
      },
      ...db.noteFolders,
    ]

    writeMockDb(db)
    return newEvent
  }

  if (!payload.organizerId) {
    throw new ApiError(422, 'ORGANIZER_REQUIRED', 'Choose an organizer team first.')
  }
  if (payload.capacity !== undefined) {
    throw new ApiError(
      501,
      'EVENT_CAPACITY_UNAVAILABLE',
      'Event capacity is not supported by the backend yet.',
    )
  }

  const venueId = await resolveVenueId(payload.venueName, payload.venueAddress)
  const created = await apiRequest<{ slug: string }>(
    `/organizers/${encodeURIComponent(payload.organizerId)}/events`,
    {
      method: 'POST',
      body: {
        title: payload.title.trim(),
        type: payload.type,
        description: payload.description.trim(),
        visibility: 'PRIVATE',
        startAt: payload.startAt,
        endAt: payload.endAt,
        timezone: getUserTimezone(),
        defaultLanguage: 'EN',
        registrationRequired: true,
        venueId,
      },
    },
  )
  return getBackendEvent(created.slug)
}

export async function updateEvent(
  eventId: string,
  payload: Partial<EventWritePayload>,
): Promise<EventDetail> {
  if (USE_MOCK_API) {
    await mockDelay(150)
    const db = readMockDb()
    const index = db.events.findIndex(
      (e) => e.id === eventId || e.slug === eventId,
    )
    if (index === -1) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }

    const current = db.events[index]
    const updated: EventDetail = {
      ...current,
      title: payload.title !== undefined ? payload.title.trim() : current.title,
      type: payload.type ?? current.type,
      description:
        payload.description !== undefined
          ? payload.description.trim()
          : current.description,
      startAt: payload.startAt ?? current.startAt,
      endAt: payload.endAt ?? current.endAt,
      status: payload.status ?? current.status,
      visibility:
        payload.status === 'PUBLISHED'
          ? 'PUBLIC'
          : payload.status === 'DRAFT'
            ? 'PRIVATE'
            : current.visibility,
      venue:
        payload.venueName !== undefined || payload.venueAddress !== undefined
          ? {
              id: current.venue?.id ?? `venue-${Date.now()}`,
              name: payload.venueName ?? current.venue?.name ?? '',
              address: payload.venueAddress ?? current.venue?.address ?? '',
              city:
                (payload.venueName ?? current.venue?.name ?? '')
                  .split(',')
                  .pop()
                  ?.trim() ?? current.venue?.city,
              hall: current.venue?.hall ?? 'Hall A',
            }
          : current.venue,
    }

    db.events[index] = updated
    writeMockDb(db)
    return updated
  }

  if (payload.capacity !== undefined) {
    throw new ApiError(
      501,
      'EVENT_CAPACITY_UNAVAILABLE',
      'Event capacity is not supported by the backend yet.',
    )
  }

  const current = await getBackendEvent(eventId)
  const body: {
    title?: string
    type?: EventType
    description?: string
    startAt?: string
    endAt?: string
    status?: EventStatus
    visibility?: EventVisibility
    venueId?: string | null
  } = {}

  if (payload.title !== undefined) body.title = payload.title.trim()
  if (payload.type !== undefined) body.type = payload.type
  if (payload.description !== undefined) {
    body.description = payload.description.trim()
  }
  if (payload.startAt !== undefined) body.startAt = payload.startAt
  if (payload.endAt !== undefined) body.endAt = payload.endAt
  if (payload.status !== undefined) {
    body.status = payload.status
    if (payload.status === 'PUBLISHED') body.visibility = 'PUBLIC'
    if (payload.status === 'DRAFT') body.visibility = 'PRIVATE'
  }
  if (payload.venueName !== undefined || payload.venueAddress !== undefined) {
    body.venueId = await resolveVenueId(
      payload.venueName ?? current.venue?.name,
      payload.venueAddress ?? current.venue?.address,
    )
  }

  await apiRequest<unknown>(`/events/${current.id}`, {
    method: 'PATCH',
    body,
  })
  return getBackendEvent(current.slug)
}

export async function registerForEvent(eventId: string): Promise<EventDetail> {
  if (USE_MOCK_API) {
    await mockDelay(160)
    const db = readMockDb()
    if (!db.currentUser) {
      throw new ApiError(401, 'UNAUTHENTICATED', 'Sign in to register.')
    }
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    if (!event.isRegistered) {
      event.isRegistered = true
      event.registeredCount = (event.registeredCount ?? 0) + 1
      event.registrationId = `REG-${event.slug.slice(0, 6).toUpperCase()}-${Math.floor(Math.random() * 9000 + 1000)}`
    }

    if (!db.noteFolders.some((f) => f.eventId === event.id)) {
      db.noteFolders = [
        {
          id: `folder-${event.id}`,
          eventId: event.id,
          eventSlug: event.slug,
          name: event.title,
          createdAt: new Date().toISOString(),
          noteCount: 0,
        },
        ...db.noteFolders,
      ]
    }

    writeMockDb(db)
    return { ...event }
  }

  const id = await resolveEventId(eventId)
  await apiRequest(`/events/${id}/registrations/me`, { method: 'PUT' })
  return getEventBySlug(eventId)
}

export async function cancelEventRegistration(
  eventId: string,
): Promise<EventDetail> {
  if (USE_MOCK_API) {
    await mockDelay(140)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    if (event.isRegistered) {
      event.isRegistered = false
      event.registeredCount = Math.max(0, (event.registeredCount ?? 0) - 1)
      event.registrationId = null
    }
    writeMockDb(db)
    return { ...event }
  }

  const id = await resolveEventId(eventId)
  await apiRequest<void>(`/events/${id}/registrations/me`, {
    method: 'DELETE',
  })
  return getEventBySlug(eventId)
}

export async function listEventTasks(eventId: string): Promise<StaffTask[]> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    const targetId = event?.id ?? eventId
    return db.tasks.filter((t) => t.eventId === targetId)
  }

  const id = await resolveEventId(eventId)
  return allPages<StaffTask>(`/events/${id}/tasks`)
}

export async function createEventTask(
  eventId: string,
  payload: TaskCreatePayload,
): Promise<StaffTask> {
  if (USE_MOCK_API) {
    await mockDelay(150)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    const targetId = event?.id ?? eventId
    const assignee = event?.team.find((m) => m.userId === payload.assigneeId)
    const colors: TaskStickerColor[] = ['pink', 'grey', 'white']
    const color = colors[db.tasks.length % colors.length]

    const task: StaffTask = {
      id: `task-${Date.now()}`,
      eventId: targetId,
      title: payload.title.trim(),
      description: payload.description?.trim() ?? null,
      status: 'TODO',
      priority: payload.priority ?? 'NORMAL',
      dueAt: payload.dueAt,
      assigneeId: payload.assigneeId,
      assigneeName: assignee?.name ?? 'Unassigned',
      stickerColor: color,
      createdAt: new Date().toISOString(),
      completedAt: null,
    }
    db.tasks = [task, ...db.tasks]
    writeMockDb(db)
    return task
  }

  const id = await resolveEventId(eventId)
  return apiRequest<StaffTask>(`/events/${id}/tasks`, {
    method: 'POST',
    body: payload,
  })
}

export async function updateEventTask(
  eventId: string,
  taskId: string,
  payload: TaskUpdatePayload,
): Promise<StaffTask> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    const index = db.tasks.findIndex((t) => t.id === taskId)
    if (index === -1) {
      throw new ApiError(404, 'TASK_NOT_FOUND', 'Task not found.')
    }
    const existing = db.tasks[index]
    const nextAssigneeId =
      payload.assigneeId !== undefined ? payload.assigneeId : existing.assigneeId
    const assignee = event?.team.find((m) => m.userId === nextAssigneeId)
    const nextStatus = payload.status ?? existing.status

    const updated: StaffTask = {
      ...existing,
      title: payload.title ?? existing.title,
      status: nextStatus,
      assigneeId: nextAssigneeId,
      assigneeName:
        payload.assigneeId !== undefined
          ? (assignee?.name ?? 'Unassigned')
          : existing.assigneeName,
      dueAt: payload.dueAt !== undefined ? payload.dueAt : existing.dueAt,
      completedAt:
        nextStatus === 'DONE'
          ? (existing.completedAt ?? new Date().toISOString())
          : null,
    }
    db.tasks[index] = updated
    writeMockDb(db)
    return updated
  }

  const id = await resolveEventId(eventId)
  return apiRequest<StaffTask>(`/events/${id}/tasks/${taskId}`, {
    method: 'PATCH',
    body: payload,
  })
}

export async function getEventStaff(
  eventId: string,
): Promise<EventStaffList> {
  if (USE_MOCK_API) {
    await mockDelay()
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const items = event.team.map((member) => toMockStaffMember(member, event.id))
    return {
      items,
      total: items.length,
      checkedInCount: items.filter((item) => item.checkedInAt !== null).length,
    }
  }

  const id = await resolveEventId(eventId)
  return apiRequest<EventStaffList>(`/events/${id}/staff?limit=100`)
}

export async function checkInSelfAsStaff(
  eventId: string,
): Promise<EventStaffMember> {
  if (USE_MOCK_API) {
    await mockDelay(140)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const member = event.team.find((m) => m.userId === db.currentUser?.id)
    if (!member) {
      throw new ApiError(
        404,
        'STAFF_NOT_FOUND',
        'You are not on this event team.',
      )
    }
    if (!member.checkedInAt) {
      member.checkedInAt = new Date().toISOString()
      event.myCheckedInAt = member.checkedInAt
    }
    syncMockAttendanceStaffRecord(db, event.id, member.userId, member.checkedInAt)
    writeMockDb(db)
    return toMockStaffMember(member, event.id)
  }

  const id = await resolveEventId(eventId)
  return apiRequest<EventStaffMember>(`/events/${id}/staff/me/check-in`, {
    method: 'PUT',
  })
}

export async function checkOutSelfAsStaff(eventId: string): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const member = event.team.find((m) => m.userId === db.currentUser?.id)
    if (!member) {
      throw new ApiError(
        404,
        'STAFF_NOT_FOUND',
        'You are not on this event team.',
      )
    }
    member.checkedInAt = null
    event.myCheckedInAt = null
    syncMockAttendanceStaffRecord(db, event.id, member.userId, null)
    writeMockDb(db)
    return
  }

  const id = await resolveEventId(eventId)
  await apiRequest<void>(`/events/${id}/staff/me/check-in`, {
    method: 'DELETE',
  })
}

export async function assignEventStaff(
  eventId: string,
  payload: EventStaffCreatePayload,
): Promise<EventStaffMember> {
  if (USE_MOCK_API) {
    await mockDelay(160)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const normalized = payload.email.trim().toLowerCase()
    const displayName = normalized
      .split('@')[0]
      .split(/[._-]/)
      .filter(Boolean)
      .map((part) => part[0].toUpperCase() + part.slice(1))
      .join(' ')

    const member: EventTeamMember = {
      id: `tm-${Date.now()}`,
      userId: `user-${Date.now()}`,
      name: displayName || normalized,
      email: normalized,
      roleLabel: payload.roleLabel,
      isOwner: false,
    }
    event.team.push(member)
    writeMockDb(db)
    return toMockStaffMember(member, event.id)
  }

  const id = await resolveEventId(eventId)
  return apiRequest<EventStaffMember>(`/events/${id}/staff`, {
    method: 'POST',
    body: { email: payload.email, roleLabel: payload.roleLabel },
  })
}

export async function updateEventStaff(
  eventId: string,
  userId: string,
  payload: EventStaffUpdatePayload,
): Promise<EventStaffMember> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const member = event.team.find(
      (m) => m.userId === userId || m.id === userId,
    )
    if (!member) {
      throw new ApiError(404, 'STAFF_NOT_FOUND', 'Team member not found.')
    }
    if (payload.roleLabel !== undefined) {
      member.roleLabel = payload.roleLabel
    }
    if (payload.checkedIn !== undefined) {
      member.checkedInAt = payload.checkedIn
        ? (member.checkedInAt ?? new Date().toISOString())
        : null
      syncMockAttendanceStaffRecord(
        db,
        event.id,
        member.userId,
        member.checkedInAt,
      )
    }
    writeMockDb(db)
    return toMockStaffMember(member, event.id)
  }

  const id = await resolveEventId(eventId)
  const body: EventStaffUpdatePayload = {}
  if (payload.checkedIn !== undefined) body.checkedIn = payload.checkedIn
  if (payload.roleLabel !== undefined) body.roleLabel = payload.roleLabel
  return apiRequest<EventStaffMember>(
    `/events/${id}/staff/${encodeURIComponent(userId)}`,
    {
      method: 'PATCH',
      body,
    },
  )
}

export async function removeEventStaff(
  eventId: string,
  userId: string,
): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(120)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    event.team = event.team.filter(
      (member) => member.userId !== userId && member.id !== userId,
    )
    writeMockDb(db)
    return
  }

  const id = await resolveEventId(eventId)
  await apiRequest<void>(`/events/${id}/staff/${encodeURIComponent(userId)}`, {
    method: 'DELETE',
  })
}

export async function inviteTeammate(
  eventId: string,
  email: string,
  roleLabel: string,
): Promise<EventTeamMember> {
  if (USE_MOCK_API) {
    await mockDelay(160)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const normalized = email.trim().toLowerCase()
    const displayName = normalized
      .split('@')[0]
      .split(/[._-]/)
      .filter(Boolean)
      .map((part) => part[0].toUpperCase() + part.slice(1))
      .join(' ')

    const member: EventTeamMember = {
      id: `tm-${Date.now()}`,
      userId: `user-${Date.now()}`,
      name: displayName || normalized,
      email: normalized,
      roleLabel,
      isOwner: roleLabel.toLowerCase() === 'owner',
    }
    event.team.push(member)
    writeMockDb(db)
    return member
  }

  const id = await resolveEventId(eventId)
  const member = await apiRequest<EventStaffMember>(`/events/${id}/staff`, {
    method: 'POST',
    body: { email, roleLabel },
  })
  return toEventTeamMember(member)
}

export async function sendEventNotification(
  eventId: string,
  payload: SendNotificationPayload,
): Promise<{ deliveredTo: number }> {
  if (USE_MOCK_API) {
    await mockDelay(200)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    if (!event) {
      throw new ApiError(404, 'EVENT_NOT_FOUND', 'Event not found.')
    }
    const deliveredTo =
      payload.audience === 'ALL_REGISTERED'
        ? event.registeredCount
        : event.inPlansCount

    db.updates = [
      {
        id: `upd-${Date.now()}`,
        eventId: event.id,
        channel:
          payload.audience === 'SESSION_PLANS'
            ? 'scheduleChanges'
            : 'announcements',
        body: payload.message.trim(),
        sentAt: new Date().toISOString(),
      },
      ...db.updates,
    ]
    writeMockDb(db)
    return { deliveredTo: deliveredTo ?? 0 }
  }

  const id = await resolveEventId(eventId)
  const response = await apiRequest<BackendEventNotification>(
    `/events/${encodeURIComponent(id)}/notifications`,
    {
      method: 'POST',
      body: {
        audience: payload.audience,
        channel: 'ANNOUNCEMENT',
        body: payload.message.trim(),
        sendEmail: payload.email,
        sendWebPush: payload.webPush,
      },
    },
  )
  return { deliveredTo: response.recipientCount }
}

export async function submitEventFeedback(
  eventId: string,
  payload: EventFeedbackPayload,
): Promise<EventFeedbackRecord> {
  if (USE_MOCK_API) {
    await mockDelay(180)
    const db = readMockDb()
    const event = db.events.find((e) => e.id === eventId || e.slug === eventId)
    const targetId = event?.id ?? eventId
    const record: EventFeedbackRecord = {
      ...payload,
      id: `fb-${Date.now()}`,
      eventId: targetId,
      submittedAt: new Date().toISOString(),
    }
    db.feedbacks = [
      record,
      ...db.feedbacks.filter((f) => f.eventId !== targetId),
    ]
    if (event) {
      event.feedbackSubmitted = true
    }
    writeMockDb(db)
    return record
  }

  const id = await resolveEventId(eventId)
  const response = await apiRequest<BackendEventFeedback>(
    `/events/${encodeURIComponent(id)}/feedback/me`,
    {
      method: 'PUT',
      body: {
        overallRating: payload.overallRating,
        venueRating: toVenueRatingScore(payload.venueRating),
        sessionRatings: Object.entries(payload.sessionRatings).map(
          ([agendaItemId, rating]) => ({ agendaItemId, rating }),
        ),
        comment: payload.comment,
      },
    },
  )
  return {
    id: response.id,
    eventId: response.eventId,
    overallRating: response.overallRating,
    venueRating: fromVenueRatingScore(response.venueRating),
    sessionRatings: Object.fromEntries(
      response.sessionRatings.map((item) => [item.agendaItemId, item.rating]),
    ),
    comment: response.comment,
    submittedAt: response.submittedAt,
  }
}
