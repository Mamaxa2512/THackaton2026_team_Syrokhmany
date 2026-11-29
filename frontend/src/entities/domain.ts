/**
 * Domain models synchronized with diag.improved.plantuml, openapi.json, and prototype-spec.md.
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
export type EventUiRole = 'ORGANIZER' | 'PARTICIPANT'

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
export type TaskStickerColor = 'pink' | 'grey' | 'white'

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

export type UpdateChannelKey =
  | 'scheduleChanges'
  | 'reminders'
  | 'announcements'
  | 'partnersOffers'

export interface User {
  id: string
  email: string
  name: string | null
  nickname?: string | null
  company?: string | null
  contacts?: string | null
  avatarUrl?: string | null
  showNameToAttendees?: boolean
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
  city?: string | null
  hall?: string | null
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
  capacity?: number | null
  coverUrl?: string | null
  organizer?: Organizer
  venue?: Venue | null
}

export interface UserEventItem extends EventSummary {
  role: EventUiRole
  isRegistered: boolean
  feedbackSubmitted: boolean
  registeredCount: number | null
  checkedInCount?: number | null
  staffCount?: number | null
  staffCheckedInCount?: number | null
  inPlansCount: number | null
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
  speechText?: string | null
  room?: Room | null
  track?: Track | null
  speakers?: Array<{ speaker: Speaker; role: SpeakerRole }>
}

export interface EventDetail extends UserEventItem {
  tracks: Track[]
  agenda: AgendaItem[]
  perks: EventPerk[]
  team: EventTeamMember[]
  selectedAgendaItemIds: string[]
  registrationId?: string | null
  myCheckedInAt?: string | null
  myPassCode?: string | null
}

export interface EventTeamMember {
  id: string
  userId: string
  name: string
  email: string
  role?: EventRole
  roleLabel: string
  isOwner: boolean
  checkedInAt?: string | null
  passCode?: string
}

export type AttendancePersonRole = 'ATTENDEE' | 'STAFF'

export interface EventAttendeeRecord {
  registrationId: string
  eventId: string
  userId: string
  name: string
  email?: string | null
  company?: string | null
  role: AttendancePersonRole
  roleLabel?: string
  status: RegistrationStatus
  passCode?: string
  createdAt: string
  checkedInAt: string | null
}

export interface AttendanceSummary {
  eventId: string
  eventSlug: string
  attendeesRegistered: number
  attendeesCheckedIn: number
  staffTotal: number | null
  staffCheckedIn: number | null
  records: EventAttendeeRecord[]
}

export interface EventRegistration {
  id: string
  eventId: string
  userId: string
  passCode?: string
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
  assigneeName?: string | null
  stickerColor?: TaskStickerColor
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

export interface EventUpdateChannelPrefs {
  scheduleChanges: boolean
  reminders: boolean
  announcements: boolean
  partnersOffers: boolean
}

export interface EventUpdateMessage {
  id: string
  eventId: string
  channel: UpdateChannelKey
  title?: string
  body: string
  sentAt: string
  isPartner?: boolean
}

export interface NoteFolder {
  id: string
  eventId: string | null
  eventSlug: string | null
  name: string
  createdAt: string
  noteCount: number
  position?: number
}

export interface NoteItem {
  id: string
  folderId: string
  title: string
  body: string
  updatedAt: string
  position?: number
}

export type VenueRating = 'GOOD' | 'OK' | 'POOR'

export interface EventFeedbackPayload {
  overallRating: number
  organizerRating: number
  venueRating: VenueRating | null
  sessionRatings: Record<string, number>
  comment: string
}

export interface EventFeedbackRecord extends EventFeedbackPayload {
  id: string
  eventId: string
  submittedAt: string
}

export interface EventQuestionRecord {
  id: string
  eventId: string
  question: string
  answer: string | null
  createdAt: string
  answeredAt: string | null
}

export interface EventQuestionManagerRecord extends EventQuestionRecord {
  userId: string
  userName: string | null
}

export interface EventExpectationRecord {
  id: string
  eventId: string
  expectation: string
  createdAt: string
  updatedAt: string
}

export interface EventFeedbackSummary {
  eventId: string
  averageOverallRating: number | null
  overallRatingCount: number
  averageOrganizerRating: number | null
  organizerRatingCount: number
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
