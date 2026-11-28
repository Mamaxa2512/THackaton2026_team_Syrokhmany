export const en = {
  app: {
    brand: 'DT Events',
    subtitle: 'Digital Event Experience',
    offlineBanner: 'You are offline — showing cached data.',
    loading: 'Loading...',
  },
  nav: {
    events: 'Events',
    myPlan: 'My Plan',
    staff: 'Organizer',
    profile: 'Profile',
  },
  pages: {
    eventsTitle: 'Upcoming Events',
    eventsDescription:
      'Public catalog for Deutsche Telekom events. Ready to connect to the API or mock data.',
    myPlanTitle: 'My Personal Plan',
    myPlanDescription:
      'Your saved agenda slots and event registrations will appear here — available even offline.',
    staffTitle: 'Organizer & Staff Console',
    staffDescription:
      'Manage events, schedule sessions, staff tasks, and attendee check-in.',
    profileTitle: 'Profile & Settings',
    profileDescription:
      'Email sign-in, push notifications, and automatically detected timezone.',
    detectedTimezone: 'Detected timezone',
  },
} as const

export type Dictionary = typeof en
