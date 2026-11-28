/**
 * Domain models synchronized with diag.improved.plantuml.
 */

export type Language = 'EN' | 'SK' | 'RU' | 'OTHER'

export type EventType =
  | 'CONFERENCE'
  | 'HACKATHON'
  | 'WORKSHOP'
  | 'GAMEJAM'
  | 'MEETUP'
  | 'OTHER'

export type EventStatus = 'DRAFT' | 'PUBLISHED' | 'CANCELLED'
export type EventVisibility = 'PRIVATE' | 'UNLISTED' | 'PUBLIC'
export type EventPhase = 'upcoming' | 'live' | 'ended'

export type PerkCategory = 'MERCH' | 'DRINK' | 'FOOD' | 'SERVICE' | 'OTHER'

export type GlobalRole = 'USER' | 'ADMIN'
export type UserStatus = 'PENDING' | 'ACTIVE' | 'BLOCKED' | 'DELETED'
export type OrganizerRole = 'OWNER' | 'ADMIN' | 'MANAGER' | 'MEMBER'
export type EventRole = 'LEAD' | 'STAFF' | 'VOLUNTEER' | 'SPEAKER'

export type AgendaItemType =
  | 'MAIN_PROGRAM'
  | 'SESSION'
  | 'BREAK'
  | 'LOGISTICS'
  | 'NETWORKING'

export type SessionFormat =
  | 'TALK'
  | 'WORKSHOP'
  | 'PANEL'
  | 'ROUNDTABLE'
  | 'COMPETITION'
  | 'OTHER'

export type SessionStatus =
  | 'DRAFT'
  | 'SCHEDULED'
  | 'LIVE'
  | 'FINISHED'
  | 'CANCELLED'

export type SpeakerRole = 'SPEAKER' | 'MODERATOR' | 'HOST'

export type RegistrationStatus =
  | 'PENDING'
  | 'CONFIRMED'
  | 'CANCELLED'
  | 'ATTENDED'
  | 'NO_SHOW'

export type TaskStatus = 'TODO' | 'IN_PROGRESS' | 'BLOCKED' | 'DONE'
export type TaskPriority = 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT'

export type NotificationType =
  | 'SLOT_REMINDER'
  | 'PLAN_DIGEST'
  | 'SCHEDULE_CHANGE'
  | 'REGISTRATION_CONFIRMED'
  | 'EVENT_REMINDER'
  | 'TASK_ASSIGNED'
  | 'TASK_DUE'
  | 'EVENT_CANCELLED'

export type NotificationStatus = 'SCHEDULED' | 'SENT' | 'FAILED' | 'CANCELLED'
export type DeliveryChannel = 'PUSH' | 'EMAIL'

export interface User {
  id: string
  email: string
  name: string | null
  locale: Language
  timezone: string
  globalRole: GlobalRole
  status: UserStatus
  notificationsEnabled: boolean
}

export interface Organizer {
  id: string
  name: string
  slug: string
  description: string | null
  logoUrl: string | null
}

export interface Venue {
  id: string
  name: string
  address: string
}

export interface Room {
  id: string
  name: string
  floor: string | null
  capacity: number | null
  mapX: number | null
  mapY: number | null
}

export interface Track {
  id: string
  name: string
  color: string
}

export interface Speaker {
  id: string
  name: string
  bio: string | null
  company: string | null
  links: Record<string, string> | null
}

export interface TimeSlot {
  startAt: string
  endAt: string
  timezone: string
}

export interface EventSummary {
  id: string
  slug: string
  title: string
  description: string
  type: EventType
  status: EventStatus
  visibility: EventVisibility
  startAt: string
  endAt: string
  timezone: string
  defaultLanguage: Language
  registrationRequired: boolean
  organizer?: Organizer
  venue?: Venue | null
}

export interface EventPerk {
  id: string
  category: PerkCategory
  name: string
  description: string | null
  imageUrl: string | null
  sizes: string[] | null
  note: string | null
  locationNote: string | null
  availableFrom: string | null
  availableUntil: string | null
  position: number
  isActive: boolean
}

export interface AgendaItem {
  id: string
  title: string
  type: AgendaItemType
  order: number
  timeSlot: TimeSlot
  description?: string | null
  format?: SessionFormat
  status?: SessionStatus
  language?: Language
  onlineUrl?: string | null
  room?: Room | null
  track?: Track | null
  speakers?: Array<{ speaker: Speaker; role: SpeakerRole }>
}

export interface EventRegistration {
  id: string
  eventId: string
  userId: string
  status: RegistrationStatus
  createdAt: string
  checkedInAt: string | null
}

export interface AgendaSelection {
  agendaItemId: string
  createdAt: string
}

export interface StaffTask {
  id: string
  eventId: string
  title: string
  description: string | null
  status: TaskStatus
  priority: TaskPriority
  dueAt: string | null
  assigneeId: string | null
  createdAt: string
  completedAt: string | null
}

export interface ScheduledNotification {
  id: string
  type: NotificationType
  sendAt: string
  status: NotificationStatus
  channel: DeliveryChannel
  sentAt: string | null
  params: Record<string, unknown>
}

export type CalendarProvider = 'GOOGLE' | 'MICROSOFT'
export type CalendarConnectionStatus =
  | 'ACTIVE'
  | 'REAUTH_REQUIRED'
  | 'REVOKED'
  | 'ERROR'

export interface CalendarConnection {
  id: string
  provider: CalendarProvider
  account: string
  status: CalendarConnectionStatus
  syncEnabled: boolean
  lastSyncedAt: string | null
  createdAt: string
  missingEventCount: number
}
