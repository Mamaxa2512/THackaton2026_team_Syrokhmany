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
  calendar: {
    title: 'Calendar sync',
    description:
      'Keep your personal plan up to date in Google Calendar or Microsoft Outlook.',
    hint: 'Events are written to a separate calendar called Event Experience — My Plan, never to your primary calendar. Calendar reminders stay off, because the app sends its own notifications.',
    connectGoogle: 'Connect Google Calendar',
    connectMicrosoft: 'Connect Microsoft Calendar',
    googleName: 'Google Calendar',
    microsoftName: 'Microsoft Outlook',
    reconnect: 'Reconnect',
    connectedAs: 'Connected as',
    statusActive: 'Connected',
    statusReauth: 'Reconnect required',
    statusError: 'Sync error',
    statusRevoked: 'Disconnected',
    reauthBanner: 'Access expired. Reconnect to keep your plan in sync.',
    errorBanner: 'Sync stopped because the calendar provider returned an error.',
    syncEnabled: 'Sync enabled',
    enableSync: 'Enable sync',
    disableSync: 'Disable sync',
    lastSynced: 'Last synced',
    neverSynced: 'Not synced yet',
    noConnections: 'No calendar is connected yet.',
    disconnect: 'Disconnect',
    confirmDisconnect: 'Disconnect this calendar and stop syncing your plan?',
    deleteCalendar: 'Also delete the Event Experience calendar',
    cancel: 'Cancel',
    connectedNotice: 'Calendar connected. Your plan will sync shortly.',
    errorNotice: 'The calendar could not be connected. Please try again.',
    loadError: 'Calendar connections could not be loaded.',
    signInRequired: 'Sign in to connect and manage calendars.',
    retry: 'Try again',
    bothProvidersWarning:
      'Both Google and Microsoft are connected, so your plan will appear in two calendars. Disconnect one if you want a single copy.',
    missingEvents:
      'Some events were deleted in your calendar. They will not be recreated automatically; remove and re-add the slot to sync it again.',
  },
} as const

export type Dictionary = typeof en
