import type {
  EventDetail,
  EventFeedbackRecord,
  EventUpdateChannelPrefs,
  EventUpdateMessage,
  NoteFolder,
  NoteItem,
  StaffTask,
  User,
} from '@/entities/domain'
import { getUserTimezone } from '@/shared/lib/date'

const STORAGE_KEY = 'dt-events-mock-db-v1'

export interface MockDatabase {
  currentUser: User | null
  pendingCodes: Record<string, { code: string; name?: string; expiresAt: number }>
  events: EventDetail[]
  tasks: StaffTask[]
  updatePrefs: Record<string, EventUpdateChannelPrefs>
  updates: EventUpdateMessage[]
  noteFolders: NoteFolder[]
  notes: NoteItem[]
  feedbacks: EventFeedbackRecord[]
}

function makeIsoOffsetDays(daysFromToday: number, hour: number, minute = 0): string {
  const d = new Date()
  d.setHours(hour, minute, 0, 0)
  d.setDate(d.getDate() + daysFromToday)
  return d.toISOString()
}

function createInitialDb(): MockDatabase {
  const userTz = getUserTimezone()

  const devTrack = { id: 'track-dev', name: 'Dev', color: '#E20074' }
  const businessTrack = { id: 'track-business', name: 'Business', color: '#141416' }
  const communityTrack = { id: 'track-community', name: 'Community', color: '#8E8E93' }

  const demoUser: User = {
    id: 'user-me',
    email: 'name@telekom.com',
    name: 'Your name',
    nickname: 'your_nickname',
    company: 'Deutsche Telekom',
    contacts: 'linkedin.com/in/your-profile',
    avatarUrl: null,
    showNameToAttendees: true,
    locale: 'EN',
    timezone: userTz,
    globalRole: 'ADMIN',
    status: 'ACTIVE',
    notificationsEnabled: true,
  }

  const telekomDevDay: EventDetail = {
    id: 'evt-telekom-dev-day',
    slug: 'telekom-dev-day',
    title: 'Telekom Developer Day',
    description:
      'Two days of talks, hands-on labs and networking on networks, cloud and AI with Deutsche Telekom engineers and partners.',
    type: 'CONFERENCE',
    status: 'PUBLISHED',
    visibility: 'PUBLIC',
    // Always LIVE today + tomorrow so getEventPhase derives "live" naturally
    startAt: makeIsoOffsetDays(0, 0, 1),
    endAt: makeIsoOffsetDays(1, 23, 59),
    timezone: 'Europe/Berlin',
    defaultLanguage: 'EN',
    registrationRequired: true,
    capacity: 800,
    coverUrl: null,
    organizer: {
      id: 'org-dt',
      name: 'Telekom Event Crew',
      slug: 'telekom-event-crew',
      description: "The team behind Telekom's developer and innovation events.",
      logoUrl: null,
    },
    venue: {
      id: 'venue-bonn',
      name: 'Telekom Campus, Bonn',
      address: 'Friedrich-Ebert-Allee 140, 53113 Bonn',
      city: 'Bonn',
      hall: 'Hall A',
    },
    role: 'ORGANIZER',
    isRegistered: true,
    feedbackSubmitted: false,
    registeredCount: 824,
    inPlansCount: 412,
    registrationId: 'REG-DT-2026-8421',
    tracks: [devTrack, businessTrack, communityTrack],
    selectedAgendaItemIds: [
      'slot-keynote',
      'slot-edge-ai',
      'slot-lunch',
      'slot-day2-cloud',
    ],
    team: [
      {
        id: 'tm-1',
        userId: 'user-me',
        name: 'You',
        email: 'name@telekom.com',
        roleLabel: 'Owner',
        isOwner: true,
      },
      {
        id: 'tm-2',
        userId: 'user-anna',
        name: 'Anna Keller',
        email: 'anna.keller@telekom.com',
        roleLabel: 'Staff · Speakers',
        isOwner: false,
      },
      {
        id: 'tm-3',
        userId: 'user-ivan',
        name: 'Ivan P.',
        email: 'ivan.p@telekom.com',
        roleLabel: 'Staff · Venue',
        isOwner: false,
      },
      {
        id: 'tm-4',
        userId: 'user-marko',
        name: 'Marko B.',
        email: 'marko.b@telekom.com',
        roleLabel: 'Staff · Ops',
        isOwner: false,
      },
      {
        id: 'tm-5',
        userId: 'user-lea',
        name: 'Lea S.',
        email: 'lea.s@telekom.com',
        roleLabel: 'Staff · Catering',
        isOwner: false,
      },
    ],
    agenda: [
      {
        id: 'slot-keynote',
        title: 'Building the network of tomorrow',
        type: 'MAIN_PROGRAM',
        order: 0,
        timeSlot: {
          startAt: makeIsoOffsetDays(0, 9, 0),
          endAt: makeIsoOffsetDays(0, 9, 45),
          timezone: 'Europe/Berlin',
        },
        description: 'Keynote on autonomous 5G networks, Open APIs and AI operations.',
        format: 'TALK',
        status: 'LIVE',
        language: 'EN',
        room: {
          id: 'room-main',
          name: 'Main Hall',
          floor: 'Ground floor',
          capacity: 500,
          mapX: 0.35,
          mapY: 0.42,
        },
        track: devTrack,
        speakers: [
          {
            role: 'SPEAKER',
            speaker: {
              id: 'spk-anna',
              name: 'Anna Keller',
              bio: 'VP of Network Architecture at Deutsche Telekom.',
              company: 'Deutsche Telekom',
              links: null,
            },
          },
        ],
      },
      {
        id: 'slot-edge-ai',
        title: 'Edge AI on Telekom Cloud',
        type: 'SESSION',
        order: 1,
        timeSlot: {
          startAt: makeIsoOffsetDays(0, 10, 30),
          endAt: makeIsoOffsetDays(0, 12, 0),
          timezone: 'Europe/Berlin',
        },
        description: 'Hands-on lab deploying low-latency inference on Telekom Edge Cloud.',
        format: 'WORKSHOP',
        status: 'SCHEDULED',
        language: 'EN',
        room: {
          id: 'room-lab2',
          name: 'Lab 2',
          floor: '2nd floor · East wing',
          capacity: 60,
          mapX: 0.24,
          mapY: 0.68,
        },
        track: devTrack,
        speakers: [
          {
            role: 'SPEAKER',
            speaker: {
              id: 'spk-tomas',
              name: 'Tomas Novak',
              bio: 'Principal ML Engineer at Telekom AI Lab.',
              company: 'Telekom AI Lab',
              links: null,
            },
          },
        ],
      },
      {
        id: 'slot-open-apis',
        title: 'Open APIs for partners',
        type: 'SESSION',
        order: 2,
        timeSlot: {
          startAt: makeIsoOffsetDays(0, 10, 30),
          endAt: makeIsoOffsetDays(0, 11, 30),
          timezone: 'Europe/Berlin',
        },
        description: 'Building partner integrations using CAMARA and Network APIs.',
        format: 'PANEL',
        status: 'SCHEDULED',
        language: 'EN',
        room: {
          id: 'room-b',
          name: 'Room B',
          floor: '1st floor · West wing',
          capacity: 120,
          mapX: 0.62,
          mapY: 0.28,
        },
        track: communityTrack,
        speakers: [
          {
            role: 'SPEAKER',
            speaker: {
              id: 'spk-lena',
              name: 'Lena Weber',
              bio: 'Partner Ecosystem Lead at Deutsche Telekom.',
              company: 'Deutsche Telekom',
              links: null,
            },
          },
        ],
      },
      {
        id: 'slot-lunch',
        title: 'Lunch & networking',
        type: 'BREAK',
        order: 3,
        timeSlot: {
          startAt: makeIsoOffsetDays(0, 12, 0),
          endAt: makeIsoOffsetDays(0, 13, 0),
          timezone: 'Europe/Berlin',
        },
        description: 'Seasonal buffet, barista coffee and community tables.',
        room: {
          id: 'room-foyer',
          name: 'Foyer',
          floor: 'Ground floor',
          capacity: 800,
          mapX: 0.5,
          mapY: 0.5,
        },
        track: communityTrack,
      },
      {
        id: 'slot-day2-cloud',
        title: 'Zero-touch Kubernetes at telco scale',
        type: 'SESSION',
        order: 4,
        timeSlot: {
          startAt: makeIsoOffsetDays(1, 9, 30),
          endAt: makeIsoOffsetDays(1, 10, 30),
          timezone: 'Europe/Berlin',
        },
        description: 'Lessons from operating multi-region core telco workloads.',
        format: 'TALK',
        status: 'SCHEDULED',
        language: 'EN',
        room: {
          id: 'room-main',
          name: 'Main Hall',
          floor: 'Ground floor',
          capacity: 500,
          mapX: 0.35,
          mapY: 0.42,
        },
        track: devTrack,
        speakers: [
          {
            role: 'SPEAKER',
            speaker: {
              id: 'spk-miguel',
              name: 'Miguel Santos',
              bio: 'Principal Cloud Architect.',
              company: 'Telekom Cloud Services',
              links: null,
            },
          },
        ],
      },
      {
        id: 'slot-day2-biz',
        title: 'Enterprise B2B platform roadmap',
        type: 'SESSION',
        order: 5,
        timeSlot: {
          startAt: makeIsoOffsetDays(1, 9, 30),
          endAt: makeIsoOffsetDays(1, 10, 30),
          timezone: 'Europe/Berlin',
        },
        description: 'Upcoming enterprise connectivity and SLA commitments.',
        format: 'TALK',
        status: 'SCHEDULED',
        language: 'EN',
        room: {
          id: 'room-b',
          name: 'Room B',
          floor: '1st floor · West wing',
          capacity: 120,
          mapX: 0.62,
          mapY: 0.28,
        },
        track: businessTrack,
        speakers: [
          {
            role: 'SPEAKER',
            speaker: {
              id: 'spk-nina',
              name: 'Nina Braun',
              bio: 'Enterprise Product Director.',
              company: 'T-Systems',
              links: null,
            },
          },
        ],
      },
    ],
    perks: [],
  }

  const aiHackathon: EventDetail = {
    id: 'evt-ai-hackathon',
    slug: 'ai-hackathon-spring',
    title: 'AI Hackathon Spring',
    description:
      '48-hour online hackathon building next-gen developer tools and agentic workflows with Telekom engineers.',
    type: 'HACKATHON',
    status: 'PUBLISHED',
    visibility: 'PUBLIC',
    startAt: '2027-03-12T09:00:00Z',
    endAt: '2027-03-14T18:00:00Z',
    timezone: 'Europe/Berlin',
    defaultLanguage: 'EN',
    registrationRequired: true,
    capacity: 300,
    venue: {
      id: 'venue-online',
      name: 'Online',
      address: 'Remote · Streaming & Discord',
      city: 'Online',
      hall: 'Main Stream',
    },
    role: 'PARTICIPANT',
    isRegistered: false,
    feedbackSubmitted: false,
    registeredCount: 196,
    inPlansCount: 84,
    registrationId: null,
    tracks: [devTrack, communityTrack],
    selectedAgendaItemIds: [],
    team: [
      {
        id: 'tm-h1',
        userId: 'user-anna',
        name: 'Anna Keller',
        email: 'anna.keller@telekom.com',
        roleLabel: 'Owner',
        isOwner: true,
      },
    ],
    agenda: [
      {
        id: 'slot-hack-kickoff',
        title: 'Hackathon Kickoff & Challenge Reveal',
        type: 'MAIN_PROGRAM',
        order: 0,
        timeSlot: {
          startAt: '2027-03-12T09:00:00Z',
          endAt: '2027-03-12T10:00:00Z',
          timezone: 'Europe/Berlin',
        },
        room: {
          id: 'room-stream',
          name: 'Main Stream',
          floor: 'Online',
          capacity: null,
          mapX: null,
          mapY: null,
        },
        track: devTrack,
        speakers: [
          {
            role: 'HOST',
            speaker: {
              id: 'spk-anna',
              name: 'Anna Keller',
              bio: null,
              company: 'Deutsche Telekom',
              links: null,
            },
          },
        ],
      },
      {
        id: 'slot-hack-mentor',
        title: 'Mentor Office Hours',
        type: 'SESSION',
        order: 1,
        timeSlot: {
          startAt: '2027-03-12T14:00:00Z',
          endAt: '2027-03-12T15:30:00Z',
          timezone: 'Europe/Berlin',
        },
        room: {
          id: 'room-breakout',
          name: 'Breakout Channels',
          floor: 'Online',
          capacity: null,
          mapX: null,
          mapY: null,
        },
        track: communityTrack,
      },
    ],
    perks: [],
  }

  const cloudNativeWorkshop: EventDetail = {
    id: 'evt-cloud-native',
    slug: 'cloud-native-workshop',
    title: 'Cloud Native Workshop',
    description:
      'Practical deep-dive into Kubernetes, observability and GitOps deployments in Berlin.',
    type: 'WORKSHOP',
    status: 'PUBLISHED',
    visibility: 'PUBLIC',
    startAt: '2026-10-14T09:00:00Z',
    endAt: '2026-10-14T17:00:00Z',
    timezone: 'Europe/Berlin',
    defaultLanguage: 'EN',
    registrationRequired: true,
    capacity: 80,
    venue: {
      id: 'venue-berlin',
      name: 'Telekom Hub, Berlin',
      address: 'Winterfeldtstraße 21, 10781 Berlin',
      city: 'Berlin',
      hall: 'Studio 1',
    },
    role: 'PARTICIPANT',
    isRegistered: true,
    feedbackSubmitted: false,
    registeredCount: 74,
    inPlansCount: 68,
    registrationId: 'REG-CNW-2026-091',
    tracks: [devTrack, businessTrack],
    selectedAgendaItemIds: ['slot-cnw-1', 'slot-cnw-2', 'slot-cnw-3'],
    team: [
      {
        id: 'tm-c1',
        userId: 'user-ivan',
        name: 'Ivan P.',
        email: 'ivan.p@telekom.com',
        roleLabel: 'Owner',
        isOwner: true,
      },
    ],
    agenda: [
      {
        id: 'slot-cnw-1',
        title: 'Intro to Cloud Native',
        type: 'SESSION',
        order: 0,
        timeSlot: {
          startAt: '2026-10-14T09:00:00Z',
          endAt: '2026-10-14T10:00:00Z',
          timezone: 'Europe/Berlin',
        },
        room: {
          id: 'room-s1',
          name: 'Studio 1',
          floor: '1st floor',
          capacity: 80,
          mapX: null,
          mapY: null,
        },
        track: devTrack,
      },
      {
        id: 'slot-cnw-2',
        title: 'Kubernetes in practice',
        type: 'SESSION',
        order: 1,
        timeSlot: {
          startAt: '2026-10-14T10:30:00Z',
          endAt: '2026-10-14T12:00:00Z',
          timezone: 'Europe/Berlin',
        },
        room: {
          id: 'room-s1',
          name: 'Studio 1',
          floor: '1st floor',
          capacity: 80,
          mapX: null,
          mapY: null,
        },
        track: devTrack,
      },
      {
        id: 'slot-cnw-3',
        title: 'Q&A with the team',
        type: 'SESSION',
        order: 2,
        timeSlot: {
          startAt: '2026-10-14T14:00:00Z',
          endAt: '2026-10-14T15:00:00Z',
          timezone: 'Europe/Berlin',
        },
        room: {
          id: 'room-s1',
          name: 'Studio 1',
          floor: '1st floor',
          capacity: 80,
          mapX: null,
          mapY: null,
        },
        track: businessTrack,
      },
    ],
    perks: [],
  }

  return {
    currentUser: demoUser,
    pendingCodes: {},
    events: [telekomDevDay, aiHackathon, cloudNativeWorkshop],
    tasks: [
      {
        id: 'task-1',
        eventId: 'evt-telekom-dev-day',
        title: 'Fix Wi-Fi in Main Hall',
        description: 'Verify guest VLAN throughput before opening keynote.',
        status: 'BLOCKED',
        priority: 'URGENT',
        dueAt: '2026-03-09T12:00:00Z',
        assigneeId: 'user-ivan',
        assigneeName: 'Ivan P.',
        stickerColor: 'pink',
        createdAt: makeIsoOffsetDays(-5, 10, 0),
        completedAt: null,
      },
      {
        id: 'task-2',
        eventId: 'evt-telekom-dev-day',
        title: 'Confirm Lab 2 speakers',
        description: 'Collect slides and microphone check times.',
        status: 'IN_PROGRESS',
        priority: 'HIGH',
        dueAt: '2026-03-10T12:00:00Z',
        assigneeId: 'user-anna',
        assigneeName: 'Anna K.',
        stickerColor: 'grey',
        createdAt: makeIsoOffsetDays(-4, 11, 0),
        completedAt: null,
      },
      {
        id: 'task-3',
        eventId: 'evt-telekom-dev-day',
        title: 'Print name badges',
        description: 'Sort badges alphabetically at Hall A entrance.',
        status: 'TODO',
        priority: 'NORMAL',
        dueAt: '2026-03-11T12:00:00Z',
        assigneeId: 'user-marko',
        assigneeName: 'Marko B.',
        stickerColor: 'white',
        createdAt: makeIsoOffsetDays(-3, 9, 0),
        completedAt: null,
      },
      {
        id: 'task-4',
        eventId: 'evt-telekom-dev-day',
        title: 'Book catering for Day 2',
        description: 'Confirm vegan & allergen menu count with campus kitchen.',
        status: 'DONE',
        priority: 'LOW',
        dueAt: '2026-03-12T12:00:00Z',
        assigneeId: 'user-lea',
        assigneeName: 'Lea S.',
        stickerColor: 'grey',
        createdAt: makeIsoOffsetDays(-6, 15, 0),
        completedAt: makeIsoOffsetDays(-1, 14, 0),
      },
    ],
    updatePrefs: {
      'evt-telekom-dev-day': {
        scheduleChanges: true,
        reminders: true,
        announcements: true,
        partnersOffers: false,
      },
    },
    updates: [
      {
        id: 'upd-1',
        eventId: 'evt-telekom-dev-day',
        channel: 'scheduleChanges',
        body: 'Edge AI workshop moved to Lab 3 at 10:30.',
        sentAt: makeIsoOffsetDays(0, 10, 12),
      },
      {
        id: 'upd-2',
        eventId: 'evt-telekom-dev-day',
        channel: 'reminders',
        body: 'Keynote starts in 10 minutes in Main Hall.',
        sentAt: makeIsoOffsetDays(0, 9, 50),
      },
      {
        id: 'upd-3',
        eventId: 'evt-telekom-dev-day',
        channel: 'announcements',
        body: 'Doors open 30 minutes earlier on Saturday.',
        sentAt: makeIsoOffsetDays(-1, 16, 0),
      },
    ],
    noteFolders: [
      {
        id: 'folder-telekom-dev-day',
        eventId: 'evt-telekom-dev-day',
        eventSlug: 'telekom-dev-day',
        name: 'Telekom Developer Day',
        createdAt: makeIsoOffsetDays(-5, 9, 0),
        noteCount: 3,
      },
      {
        id: 'folder-cloud-native',
        eventId: 'evt-cloud-native',
        eventSlug: 'cloud-native-workshop',
        name: 'Cloud Native Workshop',
        createdAt: makeIsoOffsetDays(-30, 9, 0),
        noteCount: 2,
      },
      {
        id: 'folder-ai-hackathon',
        eventId: 'evt-ai-hackathon',
        eventSlug: 'ai-hackathon-spring',
        name: 'AI Hackathon Spring',
        createdAt: makeIsoOffsetDays(-2, 9, 0),
        noteCount: 0,
      },
    ],
    notes: [
      {
        id: 'note-1',
        folderId: 'folder-telekom-dev-day',
        title: 'Keynote takeaways',
        body: 'Network slicing for partner apps needs a clear SLA.\nFollow up on Open Gateway SDK roadmap.',
        updatedAt: makeIsoOffsetDays(0, 9, 40),
      },
      {
        id: 'note-2',
        folderId: 'folder-telekom-dev-day',
        title: 'Edge AI questions',
        body: 'Ask about the Lab 3 seat quota before 10:30.',
        updatedAt: makeIsoOffsetDays(-1, 17, 20),
      },
      {
        id: 'note-3',
        folderId: 'folder-telekom-dev-day',
        title: 'Panel follow-up',
        body: 'Send the Open APIs deck to Lena.',
        updatedAt: makeIsoOffsetDays(-3, 14, 10),
      },
      {
        id: 'note-4',
        folderId: 'folder-cloud-native',
        title: 'Helm chart patterns',
        body: 'Keep base values minimal and split per-environment overlays.',
        updatedAt: '2026-10-14T11:20:00Z',
      },
      {
        id: 'note-5',
        folderId: 'folder-cloud-native',
        title: 'Observability stack',
        body: 'OpenTelemetry collector sidecar vs DaemonSet comparison.',
        updatedAt: '2026-10-14T15:05:00Z',
      },
    ],
    feedbacks: [],
  }
}

let memoryFallback: MockDatabase | null = null

export function readMockDb(): MockDatabase {
  if (typeof window === 'undefined' || !window.localStorage) {
    memoryFallback ??= createInitialDb()
    return memoryFallback
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      const initial = createInitialDb()
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(initial))
      return initial
    }
    return JSON.parse(raw) as MockDatabase
  } catch {
    const initial = createInitialDb()
    return initial
  }
}

export function writeMockDb(db: MockDatabase): void {
  memoryFallback = db
  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(db))
    } catch {
      // Ignore storage quota errors in private mode
    }
  }
}

export function resetMockDb(): MockDatabase {
  const fresh = createInitialDb()
  writeMockDb(fresh)
  return fresh
}
