/** Adapts the real API resources to the prototype's event view model. */
import type {
  AgendaItem,
  EventDetail,
  EventPerk,
  EventRegistration,
  EventSummary,
  EventTeamMember,
  OrganizerRole,
  User,
  UserEventItem,
} from '@/entities/domain'
import { getCurrentUser } from '@/shared/api/auth'
import { apiRequest, ApiError } from '@/shared/api/client'

interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

interface MyRegistration extends EventRegistration {
  passCode: string
  feedbackSubmitted: boolean
  event: EventSummary
}

interface BackendStaffMember {
  id: string
  eventId: string
  userId: string
  name: string | null
  email: string
  roleLabel: string | null
  checkedInAt: string | null
}

interface BackendStaffList {
  items: BackendStaffMember[]
  total: number
  checkedInCount: number
}

interface PublicEvent extends EventSummary {
  agenda: AgendaItem[]
  perks: EventPerk[]
}

interface Membership {
  userId: string
  role: OrganizerRole
  status: 'INVITED' | 'ACTIVE' | 'REMOVED'
}

export interface BackendPlan {
  eventId: string
  timezone: string
  days: Array<{ date: string; items: Array<{ agendaItemId: string }> }>
}

export async function allPages<T>(path: string): Promise<T[]> {
  const items: T[] = []
  let offset = 0
  while (true) {
    const separator = path.includes('?') ? '&' : '?'
    const page = await apiRequest<Page<T>>(`${path}${separator}limit=100&offset=${offset}`)
    items.push(...page.items)
    offset += page.items.length
    if (offset >= page.total || page.items.length === 0) return items
  }
}

function activeRegistration(registration: MyRegistration | undefined): boolean {
  return registration?.status === 'CONFIRMED' || registration?.status === 'ATTENDED'
}

interface PersonalEvents {
  registrations: MyRegistration[]
  teamEvents: EventSummary[]
  managedOrganizerIds: Set<string>
}

export async function getManagedOrganizerIds(
  organizerIds: string[],
  user: User | null,
): Promise<Set<string>> {
  if (!user || user.status !== 'ACTIVE') return new Set()

  const roles = await Promise.all(organizerIds.map(async (organizerId) => {
    const members = await apiRequest<Membership[]>(`/organizers/${organizerId}/members?limit=100`)
    let own = members.find((member) => member.userId === user.id)
    let offset = members.length
    let count = members.length
    while (!own && count === 100) {
      const next = await apiRequest<Membership[]>(`/organizers/${organizerId}/members?limit=100&offset=${offset}`)
      own = next.find((member) => member.userId === user.id)
      offset += next.length
      count = next.length
    }
    return own?.status === 'ACTIVE' && ['OWNER', 'ADMIN', 'MANAGER'].includes(own.role)
      ? organizerId : null
  }))
  return new Set(roles.filter((id): id is string => id !== null))
}

async function personalEvents(user: User | null): Promise<PersonalEvents> {
  if (!user || user.status !== 'ACTIVE') {
    return { registrations: [], teamEvents: [], managedOrganizerIds: new Set() }
  }
  const [registrations, teamEvents] = await Promise.all([
    allPages<MyRegistration>('/users/me/registrations'),
    allPages<EventSummary>('/users/me/events'),
  ])
  const organizerIds = [...new Set(teamEvents.flatMap((event) => event.organizer ? [event.organizer.id] : []))]
  return {
    registrations,
    teamEvents,
    managedOrganizerIds: await getManagedOrganizerIds(organizerIds, user),
  }
}

function toUserEvent(event: EventSummary, personal: PersonalEvents): UserEventItem {
  const registration = personal.registrations.find((item) => item.eventId === event.id)
  return {
    ...event,
    role: event.organizer && personal.managedOrganizerIds.has(event.organizer.id) ? 'ORGANIZER' : 'PARTICIPANT',
    isRegistered: activeRegistration(registration),
    feedbackSubmitted: registration?.feedbackSubmitted ?? false,
    registeredCount: null,
    inPlansCount: null,
  }
}

function toTeamMember(member: BackendStaffMember): EventTeamMember {
  return {
    id: member.id,
    userId: member.userId,
    name: member.name ?? member.email,
    email: member.email,
    roleLabel: member.roleLabel ?? 'Staff',
    isOwner: false,
    checkedInAt: member.checkedInAt,
  }
}

async function fetchEventTeam(eventId: string): Promise<EventTeamMember[]> {
  try {
    const page = await apiRequest<BackendStaffList>(
      `/events/${eventId}/staff?limit=100`,
    )
    return page.items.map(toTeamMember)
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.status === 401 || error.status === 403 || error.status === 404)
    ) {
      return []
    }
    throw error
  }
}

export async function listBackendEvents(): Promise<UserEventItem[]> {
  const [catalog, user] = await Promise.all([
    allPages<EventSummary>('/events'),
    getCurrentUser(),
  ])
  const personal = await personalEvents(user)
  const events = new Map<string, EventSummary>()
  for (const event of [...catalog, ...personal.registrations.map((item) => item.event), ...personal.teamEvents]) {
    events.set(event.id, event)
  }
  return [...events.values()].map((event) => toUserEvent(event, personal))
}

export function selectedIds(plan: BackendPlan): string[] {
  return plan.days.flatMap((day) => day.items.map((selection) => selection.agendaItemId))
}

export async function getBackendEvent(slugOrId: string): Promise<EventDetail> {
  const user = await getCurrentUser()
  const personal = await personalEvents(user)
  const known = [...personal.teamEvents, ...personal.registrations.map((item) => item.event)]
    .find((event) => event.id === slugOrId || event.slug === slugOrId)
  let event: PublicEvent
  try {
    event = await apiRequest<PublicEvent>(`/events/${encodeURIComponent(known?.slug ?? slugOrId)}`)
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 404 || !known) throw error
    if (personal.teamEvents.some((item) => item.id === known.id)) {
      const [agenda, perks] = await Promise.all([
        allPages<AgendaItem>(`/events/${known.id}/agenda-items`),
        allPages<EventPerk>(`/events/${known.id}/perks`),
      ])
      event = { ...known, agenda, perks }
    } else {
      // A cancelled/hidden event remains in the attendee's registrations,
      // but its public program is no longer exposed by the API.
      event = { ...known, agenda: [], perks: [] }
    }
  }
  const registration = personal.registrations.find((item) => item.eventId === event.id)
  const active = registration && activeRegistration(registration) ? registration : null
  const plan = active && event.status === 'PUBLISHED'
    ? await apiRequest<BackendPlan>(`/users/me/agenda-selections?eventId=${event.id}`)
    : null
  const tracks = new Map(event.agenda.flatMap((item) => item.track ? [[item.track.id, item.track] as const] : []))
  const team = await fetchEventTeam(event.id)
  return {
    ...toUserEvent(event, personal),
    agenda: event.agenda,
    perks: event.perks,
    tracks: [...tracks.values()],
    team,
    selectedAgendaItemIds: plan ? selectedIds(plan) : [],
    registrationId: active?.id ?? null,
    myPassCode: active?.passCode ?? null,
    myCheckedInAt: active?.checkedInAt ?? null,
  }
}

export async function resolveEventId(slugOrId: string): Promise<string> {
  if (/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(slugOrId)) {
    return slugOrId
  }
  return (await getBackendEvent(slugOrId)).id
}
