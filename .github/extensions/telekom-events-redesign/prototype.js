const $ = (selector, root = document) => root.querySelector(selector)
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)]
const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character])

const iconPaths = {
  home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"></path>',
  compass: '<circle cx="12" cy="12" r="9"></circle><path d="m15.8 8.2-2.2 5.4-5.4 2.2 2.2-5.4z"></path>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"></rect><path d="M16 3v4M8 3v4M3 10h18"></path>',
  clock: '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3 2"></path>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"></rect><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8"></path>',
  bell: '<path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"></path>',
  ticket: '<path d="M4 5h16v4a3 3 0 0 0 0 6v4H4v-4a3 3 0 0 0 0-6z"></path><path d="M13 8v2M13 14v2"></path>',
  star: '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"></path>',
  message: '<path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-5.5A7.5 7.5 0 1 1 20 11.5Z"></path><path d="M8 11h8M8 14h5"></path>',
  target: '<circle cx="12" cy="12" r="9"></circle><circle cx="12" cy="12" r="5"></circle><circle cx="12" cy="12" r="1"></circle>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM20 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"></path>',
  edit: '<path d="M12 20h9"></path><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"></path>',
  list: '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"></path>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"></path><path d="M22 2 11 13"></path>',
  check: '<path d="m5 12 4 4L19 6"></path>',
  settings: '<circle cx="12" cy="12" r="3"></circle><path d="m19.4 15 .1.1 1.4 1.1-1.5 2.6-1.7-.7a8 8 0 0 1-1.7 1l-.3 1.9h-3l-.3-1.9a8 8 0 0 1-1.7-1l-1.7.7-1.5-2.6 1.4-1.1a8 8 0 0 1 0-2l-1.4-1.1 1.5-2.6 1.7.7a8 8 0 0 1 1.7-1L12 7h3l.3 1.9a8 8 0 0 1 1.7 1l1.7-.7 1.5 2.6-1.4 1.1a8 8 0 0 1 .6 2.1Z"></path>',
  user: '<circle cx="12" cy="8" r="4"></circle><path d="M4 21a8 8 0 0 1 16 0"></path>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><path d="M14 2v6h6M8 13h8M8 17h8"></path>',
  pin: '<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"></path><circle cx="12" cy="10" r="2.5"></circle>',
  search: '<circle cx="10.8" cy="10.8" r="6.8"></circle><path d="m16 16 5 5"></path>',
  plus: '<path d="M12 5v14M5 12h14"></path>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"></path>',
  close: '<path d="m6 6 12 12M18 6 6 18"></path>',
  info: '<circle cx="12" cy="12" r="9"></circle><path d="M12 11v5M12 8h.01"></path>',
  checkCircle: '<circle cx="12" cy="12" r="9"></circle><path d="m8 12 2.5 2.5L16 9"></path>',
  alert: '<path d="m10.3 3.9-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3.1l-8-14a2 2 0 0 0-3.4 0Z"></path><path d="M12 9v4M12 17h.01"></path>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"></path>',
  map: '<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3z"></path><path d="M9 3v15M15 6v15"></path>',
  lock: '<rect x="4" y="10" width="16" height="11" rx="2"></rect><path d="M8 10V7a4 4 0 1 1 8 0v3M12 14v3"></path>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M2 14h4M10 8h4M18 16h4"></path>',
  coffee: '<path d="M4 9h13v6a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4zM17 10h2a2 2 0 0 1 0 4h-2M8 3v3M13 3v3"></path>',
  spark: '<path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"></path>',
}

const icon = (name, className = '') =>
  `<svg class="${className}" viewBox="0 0 24 24" aria-hidden="true">${iconPaths[name] ?? iconPaths.info}</svg>`
const eventStartAt = new Date(Date.now() + 8 * 24 * 60 * 60 * 1000 + 2 * 60 * 60 * 1000)
const eventEndAt = new Date(eventStartAt.getTime() + 9 * 60 * 60 * 1000)
const eventDate = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'Europe/Berlin',
}).format(eventStartAt)
const eventDateShort = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  timeZone: 'Europe/Berlin',
}).format(eventStartAt)
const eventStartInput = (() => {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Berlin',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(eventStartAt)
  const value = (type) => parts.find((part) => part.type === type)?.value ?? ''
  return `${value('year')}-${value('month')}-${value('day')}T${value('hour')}:${value('minute')}`
})()
const eventEndInput = (() => {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Berlin',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(eventEndAt)
  const value = (type) => parts.find((part) => part.type === type)?.value ?? ''
  return `${value('year')}-${value('month')}-${value('day')}T${value('hour')}:${value('minute')}`
})()
const countdownLabel = () => {
  const remaining = eventStartAt.getTime() - Date.now()
  if (Date.now() >= eventEndAt.getTime()) return 'Event ended'
  if (remaining <= 0) return 'Happening now'
  if (remaining < 60 * 60 * 1000) return `${Math.max(1, Math.ceil(remaining / 60000))} min to go`
  if (remaining < 24 * 60 * 60 * 1000) return `${Math.ceil(remaining / 3600000)} hours to go`
  return `${Math.ceil(remaining / 86400000)} days to go`
}

const screens = [
  { id: 'home', title: 'Discover events', group: 'Discover & account', icon: 'compass', route: '/' },
  { id: 'auth', title: 'Sign in', group: 'Discover & account', icon: 'lock', route: '/auth' },
  { id: 'join', title: 'Join an event', group: 'Discover & account', icon: 'ticket', route: '/join' },
  { id: 'notes', title: 'My notes', group: 'Discover & account', icon: 'folder', route: '/notes' },
  { id: 'folder', title: 'Notes folder', group: 'Discover & account', icon: 'file', route: '/notes/field-notes' },
  { id: 'profile', title: 'Profile & preferences', group: 'Discover & account', icon: 'user', route: '/profile' },
  { id: 'invitation', title: 'Team invitation', group: 'Discover & account', icon: 'users', route: '/invitations/telekom-team-invite' },
  { id: 'event-overview', title: 'Event overview', group: 'Attendee · Tech Forum', icon: 'info', route: '/events/telekom-tech-forum' },
  { id: 'now', title: 'Happening now', group: 'Attendee · Tech Forum', icon: 'clock', route: '/events/telekom-tech-forum/now' },
  { id: 'schedule', title: 'Schedule & my plan', group: 'Attendee · Tech Forum', icon: 'calendar', route: '/events/telekom-tech-forum/schedule' },
  { id: 'attendee-speeches', title: 'Speeches & speakers', group: 'Attendee · Tech Forum', icon: 'mic', route: '/events/telekom-tech-forum/speeches' },
  { id: 'updates', title: 'Event updates', group: 'Attendee · Tech Forum', icon: 'bell', route: '/events/telekom-tech-forum/updates' },
  { id: 'pass', title: 'Event pass', group: 'Attendee · Tech Forum', icon: 'ticket', route: '/events/telekom-tech-forum/pass' },
  { id: 'feedback', title: 'Rate event & organizer', group: 'Attendee · Tech Forum', icon: 'star', route: '/events/telekom-tech-forum/feedback' },
  { id: 'questions', title: 'Ask a question', group: 'Attendee · Tech Forum', icon: 'message', route: '/events/telekom-tech-forum/questions' },
  { id: 'expectations', title: 'Your goals', group: 'Attendee · Tech Forum', icon: 'target', route: '/events/telekom-tech-forum/expectations' },
  { id: 'organizer-overview', title: 'Organizer overview', group: 'Organizer · Tech Forum', icon: 'home', route: '/organizer/events/telekom-tech-forum' },
  { id: 'create-event', title: 'Create event', group: 'Organizer · Tech Forum', icon: 'plus', route: '/organizer/events/new' },
  { id: 'edit-event', title: 'Edit event', group: 'Organizer · Tech Forum', icon: 'edit', route: '/organizer/events/telekom-tech-forum/edit' },
  { id: 'organizer-agenda', title: 'Agenda management', group: 'Organizer · Tech Forum', icon: 'list', route: '/organizer/events/telekom-tech-forum/agenda' },
  { id: 'organizer-speeches', title: 'Speeches & assignments', group: 'Organizer · Tech Forum', icon: 'mic', route: '/organizer/events/telekom-tech-forum/speeches' },
  { id: 'attendance', title: 'Attendance & check-in', group: 'Organizer · Tech Forum', icon: 'check', route: '/organizer/events/telekom-tech-forum/attendance' },
  { id: 'organizer-questions', title: 'Attendee questions', group: 'Organizer · Tech Forum', icon: 'message', route: '/organizer/events/telekom-tech-forum/questions' },
  { id: 'announcements', title: 'Send announcement', group: 'Organizer · Tech Forum', icon: 'send', route: '/organizer/events/telekom-tech-forum/send' },
  { id: 'tasks', title: 'Staff tasks', group: 'Organizer · Tech Forum', icon: 'check', route: '/organizer/events/telekom-tech-forum/tasks' },
  { id: 'new-task', title: 'Create a task', group: 'Organizer · Tech Forum', icon: 'plus', route: '/organizer/events/telekom-tech-forum/tasks/new' },
  { id: 'settings', title: 'Event & team settings', group: 'Organizer · Tech Forum', icon: 'settings', route: '/organizer/events/telekom-tech-forum/settings' },
]
const noteFolders = ['Field notes', 'Ideas']
const screenById = new Map(screens.map((screen) => [screen.id, screen]))
const screenGroups = [...new Set(screens.map((screen) => screen.group))]
const stateOptions = {
  default: 'Default',
  loading: 'Loading',
  empty: 'Empty',
  error: 'Error',
  success: 'Success',
}
const allowedStates = {
  home: ['default', 'loading', 'empty', 'error'],
  'event-overview': ['default', 'loading', 'error', 'success'],
  schedule: ['default', 'loading', 'empty', 'error', 'success'],
  'attendee-speeches': ['default', 'loading', 'empty', 'error'],
  updates: ['default', 'loading', 'empty', 'error', 'success'],
  pass: ['default', 'error', 'success'],
  feedback: ['default', 'error', 'success'],
  questions: ['default', 'loading', 'empty', 'error', 'success'],
  expectations: ['default', 'error', 'success'],
  'organizer-overview': ['default', 'loading', 'error'],
  'organizer-agenda': ['default', 'loading', 'empty', 'error', 'success'],
  'organizer-speeches': ['default', 'loading', 'empty', 'error', 'success'],
  attendance: ['default', 'loading', 'empty', 'error', 'success'],
  'organizer-questions': ['default', 'loading', 'empty', 'error'],
  announcements: ['default', 'error', 'success'],
  tasks: ['default', 'loading', 'empty', 'error', 'success'],
  'new-task': ['default', 'error', 'success'],
  notes: ['default', 'loading', 'empty', 'error'],
  folder: ['default', 'empty', 'error', 'success'],
  profile: ['default', 'loading', 'error', 'success'],
  auth: ['default', 'error', 'success'],
  join: ['default', 'error', 'success'],
  invitation: ['default', 'error', 'success'],
  'create-event': ['default', 'error', 'success'],
  'edit-event': ['default', 'error', 'success'],
  settings: ['default', 'error', 'success'],
}

let currentScreen = screenById.has(location.hash.slice(1)) ? location.hash.slice(1) : 'home'
let currentState = 'default'
let mobileViewport = false
let stateWriteQueue = Promise.resolve()
let registered = false
let authMode = 'code'
let authStep = 'email'
let activeDay = 'Day 1'
let activeTrack = 'All tracks'
let speechFilter = 'All'
let updateFilter = 'all'
let attendanceFilter = 'all'
let questionFilter = 'all'
let taskFilter = 'all'
let attendeeSearch = ''
let questionSearch = ''
let eventRating = 0
let organizerRating = 0
let profilePushEnabled = false
let announcementPopupSeen = false
let selectedSpeaker = null
let savedSpeechScript = 'Good morning, everyone. Welcome to Telekom Tech Forum.\n\nToday we bring together the people shaping a more connected future. We will explore resilient networks, practical AI, and the ideas that make technology work better for everyone.\n\nThank you for being here. Let’s get started.'
let activeNoteFolder = 'Field notes'
const agendaSelections = new Set(['opening'])
const checkedInAttendees = new Set(['maria'])
const completedTasks = new Set(['venue'])
const speakerSearch = ''
const staffMembers = [
  { name: 'Jordan Lee', email: 'jordan.lee@telekom.example', initials: 'JL', role: 'Event staff' },
  { name: 'Maria Schneider', email: 'maria.schneider@telekom.example', initials: 'MS', role: 'Organizer' },
  { name: 'Samira Patel', email: 'samira.patel@telekom.example', initials: 'SP', role: 'Event staff' },
  { name: 'Alex Morgan', email: 'alex.morgan@example.com', initials: 'AM', role: 'Event staff' },
]
const attendeeQuestions = [
  { id: 'q1', question: 'Will the keynote be available to watch after the event?', person: 'Maria S.', time: '12 min ago', answered: true, answer: 'Yes. We will share the recording in the event updates after the closing session.' },
  { id: 'q2', question: 'Is there a quiet space available near the main hall?', person: 'Anonymous', time: '38 min ago', answered: false },
  { id: 'q3', question: 'Can I join a different workshop if my plans change?', person: 'Daniel K.', time: '1 hr ago', answered: false },
]
const taskItems = [
  { id: 'venue', title: 'Confirm stage microphone check', owner: 'Jordan Lee', due: 'Today · 08:30', status: 'Done' },
  { id: 'signage', title: 'Place registration desk signage', owner: 'Samira Patel', due: 'Today · 09:00', status: 'In progress' },
  { id: 'slides', title: 'Collect final keynote slides', owner: 'Maria Schneider', due: 'Today · 09:15', status: 'To do' },
]
const notes = [
  { title: 'Meet Jordan after the keynote', body: 'Ask about the resilient network pilot and share the partner brief.', folder: 'Field notes', date: 'Today · 10:40' },
  { title: 'Follow up on the AI workshop', body: 'Send a note with the model governance reading list.', folder: 'Field notes', date: 'Today · 11:15' },
  { title: 'Ideas for next quarter', body: 'Potential panel topic: designing accessible services by default.', folder: 'Ideas', date: 'Yesterday' },
]

function renderScreenOptions() {
  return screenGroups.map((group) => {
    const options = screens
      .filter((screen) => screen.group === group)
      .map((screen) => `<option value="${escapeHtml(screen.id)}">${escapeHtml(screen.title)}</option>`)
      .join('')
    return `<optgroup label="${escapeHtml(group)}">${options}</optgroup>`
  }).join('')
}

function renderSidebar() {
  return screenGroups.map((group) => {
    const links = screens
      .filter((screen) => screen.group === group)
      .map((screen) => `
        <button class="side-link" type="button" data-screen="${escapeHtml(screen.id)}" ${currentScreen === screen.id ? 'aria-current="page"' : ''}>
          ${icon(screen.icon)}<span>${escapeHtml(screen.title)}</span>
        </button>
      `)
      .join('')
    return `<section class="nav-group"><h2 class="nav-group-title">${escapeHtml(group)}</h2>${links}</section>`
  }).join('')
}

function renderBreadcrumbs() {
  const screen = screenById.get(currentScreen)
  const root = screen.group.split(' · ')[0]
  return `<button type="button" data-screen="${escapeHtml(root === 'Attendee' ? 'event-overview' : root === 'Organizer' ? 'organizer-overview' : 'home')}">${escapeHtml(root)}</button><span class="crumb-separator">/</span><button type="button" data-screen="${escapeHtml(currentScreen)}">${escapeHtml(screen.title)}</button>`
}

function renderMobileTabs() {
  let tabs
  if (currentScreen.startsWith('organizer-') || ['attendance', 'organizer-questions', 'announcements', 'tasks', 'new-task', 'create-event', 'edit-event', 'settings'].includes(currentScreen)) {
    tabs = [
      ['organizer-overview', 'Overview', 'home'],
      ['edit-event', 'Edit', 'edit'],
      ['announcements', 'Send', 'send'],
      ['tasks', 'Tasks', 'check'],
      ['settings', 'Settings', 'settings'],
    ]
  } else if (['event-overview', 'now', 'schedule', 'attendee-speeches', 'updates', 'pass', 'feedback', 'questions', 'expectations'].includes(currentScreen)) {
    tabs = [
      ['event-overview', 'Info', 'info'],
      ['schedule', 'Schedule', 'calendar'],
      ['now', 'Now', 'clock'],
      ['updates', 'Updates', 'bell'],
      ['pass', 'Pass', 'ticket'],
    ]
  } else {
    tabs = [
      ['home', 'Explore', 'compass'],
      ['notes', 'Notes', 'folder'],
      ['profile', 'Profile', 'user'],
    ]
  }
  return tabs.map(([id, label, iconName]) => `
    <button class="mobile-tab" type="button" data-screen="${id}" ${currentScreen === id ? 'aria-current="page"' : ''}>
      ${icon(iconName)}<span>${label}</span>
    </button>
  `).join('')
}

function pageHeader(title, description, kicker, actions = '') {
  return `
    <header class="page-header">
      <div class="page-title-block">
        <div class="page-kicker"><i class="live-dot" aria-hidden="true"></i>${escapeHtml(kicker)}</div>
        <h1 class="page-title">${escapeHtml(title)}</h1>
        <p class="page-description">${description}</p>
      </div>
      ${actions ? `<div class="page-actions">${actions}</div>` : ''}
    </header>
  `
}

function statePreview() {
  if (currentState === 'default') return ''
  if (currentState === 'loading') {
    return `
      <div class="state-preview" role="status">
        <div class="state-banner state-banner-loading">${icon('clock')}<div><strong>Loading state</strong><div class="skeleton-line"></div><div class="skeleton-line"></div></div></div>
      </div>
    `
  }
  if (currentState === 'empty') {
    return `
      <div class="state-preview">
        <div class="empty-state">${icon('calendar', 'empty-state-icon')}<h3>Nothing here yet</h3><p>This empty state gives a clear next step while keeping the page calm and easy to scan.</p><button class="btn btn-primary btn-small" type="button" data-action="state-empty-cta">Explore what’s next</button></div>
      </div>
    `
  }
  if (currentState === 'error') {
    return `
      <div class="state-preview">
        <div class="state-banner state-banner-error" role="alert">${icon('alert')}<div><strong>We couldn’t load this right now</strong>Your information is safe. Check your connection and try again.<div class="tiny" style="margin-top:7px"><button class="inline-link" type="button" data-action="retry">Try again</button></div></div></div>
      </div>
    `
  }
  return `
    <div class="state-preview" role="status">
      <div class="state-banner state-banner-success">${icon('checkCircle')}<div><strong>All set</strong>Your changes have been saved and are ready to view.</div></div>
    </div>
  `
}

function renderHome() {
  return `
    ${pageHeader('Find your next moment.', 'Discover events, build a personal plan, and keep every follow-up close by.', 'Discover · For you', `<button class="btn btn-secondary" type="button" data-screen="join">${icon('ticket')} Join with a code</button>`)}
    ${statePreview()}
    <article class="event-hero">
      <div class="event-hero-content">
        <span class="hero-badge">FEATURED EVENT · BERLIN</span>
        <h2>Ideas for a more connected tomorrow.</h2>
        <p>Telekom Tech Forum brings the people shaping technology together.</p>
        <div class="hero-meta">
          <span>${icon('calendar')} ${eventDate}</span>
          <span>${icon('pin')} CityCube Berlin</span>
          <span>${icon('clock')} <span data-countdown>${escapeHtml(countdownLabel())}</span></span>
        </div>
        <div class="row" style="margin-top:17px">
          <button class="btn btn-primary" type="button" data-screen="event-overview">Explore the event ${icon('arrow')}</button>
          <button class="btn btn-secondary" type="button" data-action="toggle-registration">${registered ? 'You’re registered' : 'Register'}</button>
        </div>
      </div>
    </article>
    <div class="row-between" style="margin-top:24px">
      <div><h2 class="section-heading" style="margin:0">Picked for you</h2><p class="section-subtitle" style="margin:5px 0 0">A few upcoming moments worth saving.</p></div>
      <button class="inline-link" type="button" data-action="toast" data-title="All events" data-message="You’re viewing the public event catalogue.">View all events ${icon('arrow')}</button>
    </div>
    <div class="grid grid-two" style="margin-top:12px">
      ${eventCard('Digital Trust & Identity', '28 Aug · Munich', 'Technology · Public', 'event-overview')}
      ${eventCard('Future of Work Summit', '12 Sep · Hamburg', 'People · Public', 'event-overview')}
    </div>
  `
}

function eventCard(title, date, tag, screen) {
  return `
    <article class="card event-card">
      <div class="event-card-image"><span class="tag tag-pink">${escapeHtml(tag)}</span></div>
      <div class="event-card-content">
        <div class="row-between"><h3>${escapeHtml(title)}</h3><span class="tag tag-green">Upcoming</span></div>
        <div class="event-card-meta"><span>${icon('calendar')} ${escapeHtml(date)}</span><span>${icon('pin')} Germany</span></div>
        <button class="btn btn-secondary btn-block" type="button" data-screen="${screen}">View event ${icon('arrow')}</button>
      </div>
    </article>
  `
}

function renderAuth() {
  const codeStep = authStep === 'code'
  const resetStep = authStep === 'reset'
  return `
    ${pageHeader('Welcome to your events.', 'Sign in to keep your plans, notes, and event updates together.', 'Your Telekom Events account')}
    ${statePreview()}
    <section class="card auth-card">
      <div class="auth-brand"><span class="brand-glyph" aria-hidden="true">T</span></div>
      <h2>${resetStep ? 'Reset your password' : codeStep ? 'Check your inbox' : 'Good to see you.'}</h2>
      <p>${resetStep ? 'We’ll send a reset code to your email address.' : codeStep ? 'Enter the 8-digit code we sent to alex.morgan@example.com.' : 'Use a one-time email code or your organizer password.'}</p>
      ${!codeStep && !resetStep ? `
        <div class="segmented" style="justify-content:center;margin:0 0 18px">
          <button class="segment-button" type="button" data-action="auth-mode" data-mode="code" aria-pressed="${authMode === 'code'}">Email code</button>
          <button class="segment-button" type="button" data-action="auth-mode" data-mode="password" aria-pressed="${authMode === 'password'}">Password</button>
        </div>
      ` : ''}
      ${codeStep ? `
        <form data-form="auth-code">
          <div class="code-inputs" role="group" aria-label="8-digit verification code">
            ${Array.from({ length: 8 }, (_, index) => `<input inputmode="numeric" maxlength="1" aria-label="Digit ${index + 1}" ${index === 0 ? 'autofocus' : ''} />`).join('')}
          </div>
          <button class="btn btn-primary btn-block" style="margin-top:17px" type="submit">Verify and sign in ${icon('arrow')}</button>
        </form>
        <p class="small muted" style="margin-top:14px">Didn’t get a code? <button class="inline-link" type="button" data-action="resend-code">Send it again</button></p>
      ` : resetStep ? `
        <form data-form="reset-password">
          ${field('Email address', 'email', 'email', 'alex.morgan@example.com', 'required')}
          <button class="btn btn-primary btn-block" type="submit">Send reset code ${icon('arrow')}</button>
        </form>
        <p class="small muted" style="margin-top:14px"><button class="inline-link" type="button" data-action="auth-back">Back to sign in</button></p>
      ` : authMode === 'password' ? `
        <form data-form="auth-password">
          ${field('Email address', 'email', 'email', 'you@example.com', 'required')}
          ${field('Password', 'password', 'password', 'Your password', 'required')}
          <div class="row-between small" style="margin:0 0 14px"><span></span><button class="inline-link" type="button" data-action="forgot-password">Forgot password?</button></div>
          <button class="btn btn-primary btn-block" type="submit">Sign in ${icon('arrow')}</button>
        </form>
      ` : `
        <form data-form="auth-email">
          ${field('Email address', 'email', 'email', 'you@example.com', 'required')}
          <button class="btn btn-primary btn-block" type="submit">Send me a sign-in code ${icon('arrow')}</button>
        </form>
        <p class="small muted" style="margin:14px 0 0">One-time code · no password needed for attendees</p>
      `}
    </section>
  `
}

function renderJoin() {
  return `
    ${pageHeader('You’re invited.', 'Enter your event code to find the event and continue to registration.', 'Join an event')}
    ${statePreview()}
    <div class="form-layout">
      <form class="card form-card" data-form="join-event">
        <h2>Find your event</h2>
        ${field('Event code', 'code', 'text', 'e.g. TTF-2026', 'required')}
        ${field('Email address', 'email', 'email', 'you@example.com', 'required')}
        <button class="btn btn-primary" type="submit">Continue ${icon('arrow')}</button>
      </form>
      <aside class="card card-pad">
        <span class="tag tag-pink">${icon('lock')} Private invitation</span>
        <h2 class="section-heading" style="margin-top:14px">A more personal event space</h2>
        <p class="body-copy">Use the code from your invitation to connect with this event, register, and keep your own schedule.</p>
        <div class="divider"></div>
        <p class="tiny muted">Already have an account? <button class="inline-link" type="button" data-screen="auth">Sign in</button></p>
      </aside>
    </div>
  `
}

function renderEventOverview() {
  return `
    ${pageHeader('Telekom Tech Forum', 'A day for the ideas, people, and technologies connecting what comes next.', 'Public event · Berlin', `<button class="btn btn-secondary" type="button" data-screen="schedule">${icon('calendar')} View schedule</button>`)}
    ${statePreview()}
    <article class="event-hero">
      <div class="event-hero-content">
        <span class="hero-badge">TECHNOLOGY · NETWORKS · PEOPLE</span>
        <h2>Build what connects us.</h2>
        <p>One day of talks, workshops, and meaningful conversations.</p>
        <div class="hero-meta">
          <span>${icon('calendar')} ${eventDate}</span>
          <span>${icon('pin')} CityCube Berlin</span>
          <span>${icon('clock')} <span data-countdown>${escapeHtml(countdownLabel())}</span></span>
        </div>
      </div>
    </article>
    <div class="grid grid-main-aside" style="margin-top:14px">
      <div class="stack">
        <section class="card card-pad">
          <div class="row-between"><div><span class="tag tag-green">PUBLISHED</span><span class="tag" style="margin-left:5px">Free registration</span></div><button class="inline-link" type="button" data-screen="feedback">Rate this event</button></div>
          <h2 class="section-heading" style="margin-top:14px">The next chapter starts together.</h2>
          <p class="body-copy">Meet the teams building resilient, accessible, and human-centred digital services. Hear practical stories from the field, discover fresh research, and leave with a plan you can put to work.</p>
          <div class="row" style="margin-top:15px">
            <button class="btn btn-primary" type="button" data-action="toggle-registration">${registered ? 'Registered ✓' : 'Register for this event'}</button>
            <button class="btn btn-secondary" type="button" data-screen="expectations">Set my goals</button>
          </div>
        </section>
        <section class="card card-pad">
          <div class="row-between"><h2 class="section-heading" style="margin:0">Featured in the program</h2><button class="inline-link" type="button" data-screen="schedule">Full schedule ${icon('arrow')}</button></div>
          ${agendaRow('09:30', 'Opening keynote: A network for everyone', 'Dr. Lena Fischer · Main stage', '09:30–10:15', true)}
          ${agendaRow('10:30', 'Designing trusted AI services', 'Samira Patel · Hall 2', '10:30–11:15')}
          ${agendaRow('11:30', 'From ideas to resilient systems', 'Jordan Lee · Workshop room', '11:30–12:15')}
        </section>
        <section class="card card-pad">
          <div class="row-between"><div><h2 class="section-heading" style="margin:0">On-site perks</h2><p class="section-subtitle" style="margin:5px 0 0">A read-only guide to what’s available at the venue.</p></div><span class="tag">At CityCube</span></div>
          <div class="grid grid-two" style="margin-top:12px">
            ${perkCard('coffee', 'Coffee & tea', 'Lobby café · 08:30–16:00')}
            ${perkCard('spark', 'Welcome kit', 'Registration desk · while available')}
          </div>
        </section>
      </div>
      <aside class="stack">
        <section class="card event-meta-card">
          <h2 class="section-heading" style="margin:0 0 4px">Event details</h2>
          ${metaRow('calendar', 'When', `${eventDate} · 09:00–18:00 CEST`)}
          ${metaRow('pin', 'Where', 'CityCube Berlin · Messedamm 26')}
          ${metaRow('users', 'Organized by', 'Telekom Events Team')}
          ${metaRow('clock', 'Your countdown', countdownLabel())}
        </section>
        <button class="quick-link" type="button" data-screen="pass"><span class="quick-link-icon">${icon('ticket')}</span><span class="quick-link-copy"><strong>Your event pass</strong><span>Open your check-in QR pass</span></span>${icon('arrow')}</button>
        <button class="quick-link" type="button" data-screen="attendee-speeches"><span class="quick-link-icon">${icon('mic')}</span><span class="quick-link-copy"><strong>Speaker scripts</strong><span>Read talks and meet the speakers</span></span>${icon('arrow')}</button>
        <button class="quick-link" type="button" data-screen="questions"><span class="quick-link-icon">${icon('message')}</span><span class="quick-link-copy"><strong>Ask the organizers</strong><span>Send a private event question</span></span>${icon('arrow')}</button>
      </aside>
    </div>
  `
}

function perkCard(iconName, title, detail) {
  return `<article class="quick-link" aria-label="${escapeHtml(title)}">${`<span class="quick-link-icon">${icon(iconName)}</span>`}<span class="quick-link-copy"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(detail)}</span></span></article>`
}

function metaRow(iconName, title, value) {
  const displayValue = title === 'Your countdown' ? `<span data-countdown>${escapeHtml(value)}</span>` : escapeHtml(value)
  return `<div class="meta-row"><span class="meta-icon">${icon(iconName)}</span><span class="meta-copy"><strong>${escapeHtml(title)}</strong><span>${displayValue}</span></span></div>`
}

function agendaRow(time, title, speaker, range, live = false) {
  return `
    <article class="agenda-item ${live ? 'is-live' : ''}">
      <div class="agenda-time">${escapeHtml(time)}</div>
      <div class="agenda-detail"><h3>${escapeHtml(title)}</h3><p>${escapeHtml(speaker)}</p><p class="agenda-venue">${icon('pin')} ${escapeHtml(live ? 'Main stage · Hall A' : 'CityCube Berlin')}</p></div>
      <span class="time-pill">${escapeHtml(range)}</span>
    </article>
  `
}

function renderNow() {
  return `
    ${pageHeader('Happening now', 'Your next moment at the event, with the details close at hand.', 'Live at Telekom Tech Forum', `<button class="btn btn-secondary" type="button" data-screen="schedule">${icon('calendar')} Open my plan</button>`)}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <div class="stack">
        <section class="card card-pad">
          <div class="row-between"><span class="tag tag-pink"><i class="tag-dot"></i> LIVE NOW</span><span class="small muted">09:30–10:15 · 45 min</span></div>
          <h2 class="page-title" style="font-size:23px;margin-top:14px">Opening keynote: A network for everyone</h2>
          <p class="body-copy">A conversation about resilient infrastructure, digital inclusion, and the services that keep people connected.</p>
          <div class="row" style="margin-top:13px"><span class="speaker-avatar">LF</span><span class="small"><strong>Dr. Lena Fischer</strong><span class="muted"> · Chief Network Architect</span></span></div>
          <div class="divider"></div>
          <div class="row-between"><div><div class="tiny muted">UP NEXT · 10:30</div><strong class="small">Designing trusted AI services</strong></div><button class="btn btn-quiet btn-small" type="button" data-action="add-plan" data-id="trusted-ai">${agendaSelections.has('trusted-ai') ? 'Added ✓' : 'Add to plan'}</button></div>
        </section>
        <section class="card card-pad">
          <h2 class="section-heading">Find your way</h2>
          <div class="map-illustration" role="img" aria-label="Illustrated map to CityCube Berlin"><div class="map-park"></div><span class="map-pin">${icon('pin')}</span><span class="map-label">CityCube Berlin · Hall A</span></div>
          <div class="row-between" style="margin-top:12px"><span class="small muted">Level 1 · Main stage</span><button class="inline-link" type="button" data-action="toast" data-title="Venue directions" data-message="A route to CityCube Berlin is ready in the event details.">Venue details ${icon('arrow')}</button></div>
        </section>
      </div>
      <aside class="stack">
        <section class="card card-pad">
          <div class="row-between"><h2 class="section-heading" style="margin:0">Your plan</h2><span class="tag tag-pink">${agendaSelections.size} saved</span></div>
          <p class="section-subtitle" style="margin-top:6px">A personal schedule, not a reservation.</p>
          ${agendaRow('09:30', 'Opening keynote', 'Dr. Lena Fischer', 'Main stage', true)}
          ${agendaSelections.has('trusted-ai') ? agendaRow('10:30', 'Designing trusted AI services', 'Samira Patel', 'Hall 2') : ''}
          <button class="btn btn-secondary btn-block" type="button" data-screen="schedule">${icon('calendar')} See full schedule</button>
        </section>
        <section class="card card-pad">
          <div class="row-between"><h2 class="section-heading" style="margin:0">Latest update</h2><span class="tag tag-pink">New</span></div>
          <p class="body-copy"><strong>Room update</strong><br />The 10:30 workshop has moved to Hall 2. Your plan has been updated.</p>
          <button class="inline-link" type="button" data-action="open-announcement">View announcement ${icon('arrow')}</button>
        </section>
      </aside>
    </div>
  `
}

function scheduleSessions() {
  return [
    { id: 'opening', time: '09:30', range: '09:30–10:15', title: 'Opening keynote: A network for everyone', format: 'Keynote', room: 'Main stage · Hall A', track: 'Keynotes', speaker: 'Dr. Lena Fischer', initials: 'LF', day: 'Day 1', overlap: true },
    { id: 'trusted-ai', time: '09:45', range: '09:45–10:30', title: 'Designing trusted AI services', format: 'Workshop', room: 'Hall 2 · Level 1', track: 'Practical AI', speaker: 'Samira Patel', initials: 'SP', day: 'Day 1', overlap: true },
    { id: 'resilient', time: '10:45', range: '10:45–11:30', title: 'From ideas to resilient systems', format: 'Talk', room: 'Studio 4 · Level 2', track: 'Networks', speaker: 'Jordan Lee', initials: 'JL', day: 'Day 1' },
    { id: 'accessibility', time: '12:00', range: '12:00–12:45', title: 'Accessibility as a design system', format: 'Panel', room: 'Main stage · Hall A', track: 'People & design', speaker: 'Alex Morgan', initials: 'AM', day: 'Day 1' },
    { id: 'tomorrow', time: '09:15', range: '09:15–10:00', title: 'The next generation of connected services', format: 'Keynote', room: 'Main stage · Hall A', track: 'Keynotes', speaker: 'Maria Schneider', initials: 'MS', day: 'Day 2' },
  ]
}

function renderSchedule(isOrganizer = false) {
  const visibleSessions = scheduleSessions().filter((item) => item.day === activeDay && (activeTrack === 'All tracks' || item.track === activeTrack))
  const listed = visibleSessions.map((item) => `
    <article class="agenda-item ${agendaSelections.has(item.id) ? 'is-live' : ''}">
      <div class="agenda-time">${escapeHtml(item.time)}</div>
      <div class="agenda-detail">
        <div class="row" style="flex-wrap:wrap"><h3>${escapeHtml(item.title)}</h3><span class="tag">${escapeHtml(item.format)}</span></div>
        <p class="agenda-venue">${icon('pin')} ${escapeHtml(item.room)}</p>
        <div class="speaker-line" style="margin-top:8px"><span class="speaker-avatar">${escapeHtml(item.initials)}</span><span>${escapeHtml(item.speaker)}</span></div>
      </div>
      <div class="row" style="align-self:start"><span class="time-pill">${escapeHtml(item.range)}</span>${isOrganizer ? `<button class="icon-action" type="button" aria-label="Edit ${escapeHtml(item.title)}" data-action="edit-agenda">${icon('edit')}</button>` : `<button class="btn ${agendaSelections.has(item.id) ? 'btn-quiet' : 'btn-secondary'} btn-small" type="button" data-action="${agendaSelections.has(item.id) ? 'remove-plan' : 'add-plan'}" data-id="${escapeHtml(item.id)}">${agendaSelections.has(item.id) ? 'Added ✓' : 'Add to plan'}</button>`}</div>
    </article>
  `).join('')
  return `
    ${pageHeader(isOrganizer ? 'Shape the event day.' : 'Make the day yours.', isOrganizer ? 'Build a clear, balanced program and keep session details in sync.' : 'Browse every session, then add the moments you want to remember.', isOrganizer ? 'Organizer workspace · Agenda' : 'Your schedule · Personal plan', `<button class="btn btn-secondary" type="button" data-action="export-schedule">${icon('download')} Export</button>${isOrganizer ? `<button class="btn btn-primary" type="button" data-action="add-agenda">${icon('plus')} Add session</button>` : ''}`)}
    ${statePreview()}
    <section class="card schedule-card">
      <div class="schedule-toolbar"><div><h2>${eventDate}</h2><p>${isOrganizer ? 'Agenda items · Berlin event timezone' : 'CEST · Your plan never reserves a seat'}</p></div><div class="tag tag-green"><i class="tag-dot"></i> Published</div></div>
      <div class="row-between" style="flex-wrap:wrap;margin:15px 0">
        <div class="day-tabs" role="group" aria-label="Choose event day">${['Day 1', 'Day 2'].map((day) => `<button class="day-tab" type="button" data-action="set-day" data-day="${day}" aria-pressed="${activeDay === day}">${day} · ${day === 'Day 1' ? eventDateShort : 'Day 2'}</button>`).join('')}</div>
        <button class="inline-link" type="button" data-action="export-schedule">${icon('download')} Calendar / PDF</button>
      </div>
      ${!isOrganizer ? `<div class="filter-row" role="group" aria-label="Filter by track">${['All tracks', 'Keynotes', 'Practical AI', 'Networks', 'People & design'].map((track) => `<button class="filter-chip" type="button" data-action="set-track" data-track="${escapeHtml(track)}" aria-pressed="${activeTrack === track}">${escapeHtml(track)}</button>`).join('')}</div>` : ''}
      <div style="margin-top:11px">${listed || `<div class="empty-state"><span class="empty-state-icon">${icon('calendar')}</span><h3>No sessions in this view</h3><p>Try a different day or track to see more of the program.</p><button class="btn btn-secondary btn-small" type="button" data-action="reset-filters">Show all sessions</button></div>`}</div>
    </section>
    ${!isOrganizer ? `<p class="tiny muted" style="margin-top:11px">${icon('info')} Your selections are a personal plan only. No capacity, waitlist, or seat guarantee.</p>` : ''}
  `
}

function renderAttendeeSpeeches() {
  return `
    ${pageHeader('Meet the voices behind the ideas.', 'Browse the written talk scripts, speaker details, and the schedule entry they belong to.', 'Program · Speeches', `<button class="btn btn-secondary" type="button" data-screen="schedule">${icon('calendar')} View schedule</button>`)}
    ${statePreview()}
    <div class="filter-bar"><div class="filter-row"><button class="filter-chip" type="button" aria-pressed="${speechFilter === 'All'}" data-action="speech-filter" data-filter="All">All speeches</button><button class="filter-chip" type="button" aria-pressed="${speechFilter === 'Keynote'}" data-action="speech-filter" data-filter="Keynote">Keynotes</button><button class="filter-chip" type="button" aria-pressed="${speechFilter === 'Talk'}" data-action="speech-filter" data-filter="Talk">Talks</button></div><span class="tiny muted">3 speeches · sample content</span></div>
    ${speechFilter === 'All' || speechFilter === 'Keynote' ? speechCard('opening', 'A network for everyone', 'Keynote · 09:30–10:15 · Main stage', 'Dr. Lena Fischer', 'Chief Network Architect · Telekom', true) : ''}
    ${speechFilter === 'All' ? speechCard('trusted-ai', 'Designing trusted AI services', 'Workshop · 09:45–10:30 · Hall 2', 'Samira Patel', 'Director of Responsible AI', false) : ''}
    ${speechFilter === 'All' || speechFilter === 'Talk' ? speechCard('resilient', 'From ideas to resilient systems', 'Talk · 10:45–11:30 · Studio 4', 'Jordan Lee', 'Systems Design Lead', false) : ''}
  `
}

function speechCard(id, title, schedule, speaker, role, expanded = false) {
  return `
    <article class="speech-item" data-speech-card="${escapeHtml(id)}">
      <div class="speech-header"><div><span class="tag tag-pink">${id === 'opening' ? 'Keynote' : id === 'trusted-ai' ? 'Workshop' : 'Talk'}</span><h3 style="margin-top:9px">${escapeHtml(title)}</h3></div><button class="btn btn-secondary btn-small" type="button" data-action="toggle-script" data-id="${escapeHtml(id)}">${expanded ? 'Hide script' : 'Read script'}</button></div>
      <div class="agenda-venue" style="margin-top:7px">${icon('calendar')} <span class="small muted">${escapeHtml(schedule)}</span></div>
      <div class="speaker-line" style="margin-top:10px"><span class="speaker-avatar">${escapeHtml(speaker.split(' ').map((word) => word[0]).join('').slice(0, 2))}</span><span><strong>${escapeHtml(speaker)}</strong><span class="muted"> · ${escapeHtml(role)}</span></span></div>
      <details class="speech-script" ${expanded ? 'open' : ''}><summary>Speech manuscript · plain text</summary><p>${escapeHtml(savedSpeechScript.split('\n')[0])}<br /><br />Today we bring together the people shaping a more connected future. We will explore resilient networks, practical AI, and the ideas that make technology work better for everyone.<br /><br />Thank you for being here. Let’s get started.</p></details>
    </article>
  `
}

function renderUpdates() {
  return `
    ${pageHeader('A little more in the know.', 'Important event updates arrive here so you can stay focused on the day.', 'Your event updates', `<button class="btn btn-secondary" type="button" data-action="open-announcement">${icon('bell')} Preview pop-up</button>`)}
    ${statePreview()}
    ${announcementPopupSeen ? '' : `<div class="popup-notification" role="status" style="margin-bottom:13px"><span class="announcement-icon">${icon('bell')}</span><div style="flex:1"><h3>Room update · Your plan is current</h3><p>The 10:30 workshop has moved to Hall 2. Your personal schedule reflects the change.</p></div><button class="close-button" type="button" aria-label="Dismiss update" data-action="dismiss-announcement">${icon('close')}</button></div>`}
    <div class="row-between" style="margin-bottom:12px"><div class="filter-row"><button class="filter-chip" type="button" aria-pressed="${updateFilter === 'all'}" data-action="update-filter" data-filter="all">All updates</button><button class="filter-chip" type="button" aria-pressed="${updateFilter === 'important'}" data-action="update-filter" data-filter="important">Important</button></div><span class="tiny muted">Latest first</span></div>
    <section class="card announcement-card" data-update-category="important">
      <div class="announcement-head"><span class="announcement-icon">${icon('bell')}</span><div style="flex:1"><h3>Room update · Designing trusted AI services</h3><p>Telekom Events Team · 12 minutes ago</p></div><span class="tag tag-pink">Important</span></div>
      <p class="announcement-body">The 10:30 workshop has moved from Studio 1 to <strong>Hall 2 · Level 1</strong>. Your personal schedule has been updated. See you there.</p>
      <div class="announcement-footer"><span>Sent to all registered attendees</span><button class="inline-link" type="button" data-screen="schedule">View my plan ${icon('arrow')}</button></div>
    </section>
    <section class="card announcement-card" data-update-category="info" ${updateFilter === 'important' ? 'hidden' : ''} style="margin-top:10px;border-left-color:#c8bfd0">
      <div class="announcement-head"><span class="announcement-icon" style="background:#f4f1f5;color:#716b76">${icon('info')}</span><div style="flex:1"><h3>Welcome to Telekom Tech Forum</h3><p>Telekom Events Team · Yesterday</p></div><span class="tag">Event info</span></div>
      <p class="announcement-body">Doors open at 08:30. Have your pass ready at the registration desk. The event is accessible; ask any team member if you need assistance.</p>
      <div class="announcement-footer"><span>Event-wide update</span><button class="inline-link" type="button" data-screen="pass">Open event pass ${icon('arrow')}</button></div>
    </section>
  `
}

function renderPass() {
  return `
    ${pageHeader('Your pass, ready when you are.', 'Show this pass at check-in. It is your event registration, not a ticket or seat reservation.', 'Telekom Tech Forum · Attendee pass', `<button class="btn btn-secondary" type="button" data-action="download-pass">${icon('download')} Save pass</button>`)}
    ${statePreview()}
    <div class="pass-card">
      <div class="pass-details">
        <span class="tag tag-green"><i class="tag-dot"></i> ${registered ? 'Registered' : 'Registration confirmed'}</span>
        <h2>Telekom Tech Forum</h2>
        <p class="pass-owner">Alex Morgan · alex.morgan@example.com</p>
        <div class="pass-meta-grid">
          <span>Date<strong>${eventDate}</strong></span>
          <span>Entry<strong>General admission</strong></span>
          <span>Venue<strong>CityCube Berlin</strong></span>
          <span>Doors<strong>08:30 · CEST</strong></span>
        </div>
        <div class="divider"></div>
        <p class="tiny muted">${icon('info')} Please keep your QR code private. Your pass does not reserve a seat in individual sessions.</p>
      </div>
      <div class="qr-wrap"><div class="qr-grid" aria-label="Demo QR pattern, not a real check-in code">${qrCells()}</div><span class="qr-caption">DEMO PASS · NOT SCANNABLE<br />TTF-26 · AM-0418</span></div>
    </div>
    <section class="card card-pad" style="max-width:760px;margin-top:14px">
      <div class="row-between"><div><h2 class="section-heading" style="margin:0">Getting there</h2><p class="section-subtitle" style="margin:5px 0 0">Messedamm 26 · 14055 Berlin</p></div><button class="inline-link" type="button" data-screen="event-overview">Event details ${icon('arrow')}</button></div>
      <div class="map-illustration" role="img" aria-label="Illustrated CityCube Berlin map"><div class="map-park"></div><span class="map-pin">${icon('pin')}</span><span class="map-label">CityCube Berlin</span></div>
    </section>
  `
}

function qrCells() {
  const dark = new Set()
  const addFinder = (x, y) => {
    for (let row = 0; row < 5; row += 1) {
      for (let column = 0; column < 5; column += 1) {
        if (row === 0 || column === 0 || row === 4 || column === 4 || (row >= 2 && row <= 2 && column >= 2 && column <= 2)) dark.add(`${x + column}-${y + row}`)
      }
    }
  }
  addFinder(0, 0)
  addFinder(6, 0)
  addFinder(0, 6)
  for (let row = 0; row < 11; row += 1) {
    for (let column = 0; column < 11; column += 1) {
      if ((row * 7 + column * 11 + row * column) % 4 === 0) dark.add(`${column}-${row}`)
    }
  }
  return Array.from({ length: 121 }, (_, index) => {
    const x = index % 11
    const y = Math.floor(index / 11)
    return `<span class="qr-cell ${dark.has(`${x}-${y}`) ? 'is-dark' : ''}"></span>`
  }).join('')
}

function renderFeedback() {
  return `
    ${pageHeader('Tell us what stood out.', 'Your feedback helps the event team make the next experience better for everyone.', 'Event feedback')}
    ${statePreview()}
    <form class="card form-card" style="max-width:760px" data-form="feedback">
      <span class="tag tag-pink">After Telekom Tech Forum</span>
      <h2 style="margin-top:13px">How was your experience?</h2>
      <div class="rating-row"><strong>The event overall</strong>${ratingControl('event', eventRating)}</div>
      <div class="rating-row"><strong>The organizer experience</strong>${ratingControl('organizer', organizerRating)}</div>
      <div class="field" style="margin-top:16px"><label for="feedback-comment">Anything else you’d like us to know?</label><textarea id="feedback-comment" name="comment" maxlength="2000" placeholder="Share a thought, a highlight, or an idea for next time…"></textarea></div>
      <div class="row-between"><span class="tiny muted">Your feedback is shared with the event organizers.</span><button class="btn btn-primary" type="submit">Send feedback ${icon('arrow')}</button></div>
    </form>
  `
}

function ratingControl(type, rating) {
  return `<div class="stars" role="group" aria-label="${type === 'event' ? 'Rate the event' : 'Rate the organizer'}">${[1, 2, 3, 4, 5].map((score) => `<button class="star-button ${score <= rating ? 'is-active' : ''}" type="button" aria-label="${score} out of 5 stars" aria-pressed="${score === rating}" data-action="rating" data-type="${type}" data-rating="${score}">★</button>`).join('')}</div>`
}

function renderQuestions() {
  return `
    ${pageHeader('Ask us anything about the day.', 'Your question goes privately to the event organizers. It is not visible to other attendees.', 'Private attendee questions', `<span class="tag">${attendeeQuestions.length} sent</span>`)}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <section class="card form-card">
        <h2>Send a private question</h2>
        <form data-form="attendee-question">
          ${field('Your question', 'question', 'textarea', 'What would you like to know?', 'required', 'Keep it clear and focused. The organizer team will reply here.')}
          <label class="field-check"><input type="checkbox" name="anonymous" /> <span>Send this question anonymously</span></label>
          <button class="btn btn-primary" type="submit">Send question ${icon('arrow')}</button>
        </form>
      </section>
      <aside class="card card-pad">
        <span class="tag tag-pink">${icon('lock')} Private to organizers</span>
        <h2 class="section-heading" style="margin-top:13px">Your questions, in one place.</h2>
        <p class="body-copy">Replies stay connected to this event. You’ll see an update here when the organizer team responds.</p>
        <button class="btn btn-secondary btn-block" type="button" data-screen="updates" style="margin-top:8px">View event updates</button>
      </aside>
    </div>
    <h2 class="section-heading" style="margin-top:22px">Your questions</h2>
    ${attendeeQuestions.slice(0, 2).map((question) => `
      <article class="card question-card"><h3>${escapeHtml(question.question)}</h3><div class="question-meta"><span>${escapeHtml(question.time)}</span><span>·</span><span>${question.answered ? 'Answered by event team' : 'Awaiting reply'}</span></div>${question.answered ? `<div class="question-answer">${escapeHtml(question.answer)}</div>` : ''}</article>
    `).join('')}
  `
}

function renderExpectations() {
  return `
    ${pageHeader('Make this event yours.', 'Set a few personal goals before the event. Only you can see these notes.', 'Your event goals')}
    ${statePreview()}
    <div class="form-layout">
      <form class="card form-card" data-form="expectations">
        <span class="tag tag-pink">Private to you</span>
        <h2 style="margin-top:13px">What would make today meaningful?</h2>
        <div class="field"><label for="goal-learning">Something I’d like to learn</label><textarea id="goal-learning" name="learning" placeholder="A skill, question, or idea to take home…">How teams can build more resilient digital services.</textarea></div>
        <div class="field"><label for="goal-people">Someone I’d like to meet</label><input id="goal-people" name="people" value="Someone working on accessible AI." placeholder="Who would you like to connect with?" /></div>
        <div class="field"><label for="goal-followup">A follow-up I want to remember</label><textarea id="goal-followup" name="followup" placeholder="A promise, introduction, or next step…">Share the service design reading list with Jordan.</textarea></div>
        <button class="btn btn-primary" type="submit">Save my goals ${icon('check')}</button>
      </form>
      <aside class="card card-pad">
        <span class="quick-link-icon">${icon('target')}</span>
        <h2 class="section-heading" style="margin-top:12px">A small plan goes a long way.</h2>
        <p class="body-copy">Your goals are personal. They help you focus on learning, new opportunities, partnerships, or anything else that matters to you.</p>
        <button class="quick-link btn-block" type="button" data-screen="schedule" style="margin-top:14px"><span class="quick-link-copy"><strong>Connect a goal to your day</strong><span>Review your personal plan</span></span>${icon('arrow')}</button>
      </aside>
    </div>
  `
}

function renderOrganizerOverview() {
  return `
    ${pageHeader('Good morning, Alex.', 'Your event is published. Here’s the team and event pulse at a glance.', 'Organizer workspace · Telekom Tech Forum', `<button class="btn btn-secondary" type="button" data-screen="edit-event">${icon('edit')} Edit event</button><button class="btn btn-primary" type="button" data-screen="announcements">${icon('send')} New announcement</button>`)}
    ${statePreview()}
    <div class="grid grid-three">
      ${statCard('Registered attendees', registered ? '248' : '247', '+18 this week', 'users')}
      ${statCard('Personal plans saved', '186', 'No seat reservations', 'calendar')}
      ${statCard('Team tasks', `${taskItems.filter((task) => completedTasks.has(task.id)).length}/3`, 'One needs attention', 'check')}
    </div>
    <div class="grid grid-main-aside" style="margin-top:14px">
      <section class="card card-pad">
        <div class="row-between"><div><h2 class="section-heading" style="margin:0">Your event</h2><p class="section-subtitle" style="margin:5px 0 0">A quick route to what needs you next.</p></div><span class="tag tag-green"><i class="tag-dot"></i> Published</span></div>
        <div class="grid grid-two" style="margin-top:14px">
          ${quickLink('calendar', 'Manage the agenda', 'Sessions, rooms, tracks', 'organizer-agenda')}
          ${quickLink('mic', 'Edit speeches', 'Scripts & speaker assignments', 'organizer-speeches')}
          ${quickLink('check', 'Check in attendees', 'QR and manual check-in', 'attendance')}
          ${quickLink('message', 'Review questions', 'Private attendee questions', 'organizer-questions')}
        </div>
      </section>
      <aside class="stack">
        <section class="card card-pad">
          <div class="row-between"><h2 class="section-heading" style="margin:0">Next on the timeline</h2><span class="tag tag-amber">Today</span></div>
          ${agendaRow('08:30', 'Doors open & registration', 'Welcome desk · CityCube', 'In 35 min')}
          ${agendaRow('09:30', 'Opening keynote', 'Dr. Lena Fischer · Main stage', 'In 1 hr')}
          <button class="inline-link" type="button" data-screen="organizer-agenda">Open full agenda ${icon('arrow')}</button>
        </section>
        <section class="card card-pad"><div class="row-between"><h2 class="section-heading" style="margin:0">Team pulse</h2><button class="inline-link" type="button" data-screen="settings">Manage team</button></div><div class="row" style="margin-top:14px"><span class="speaker-avatar">JL</span><span class="speaker-avatar">MS</span><span class="speaker-avatar">SP</span><span class="small muted">3 team members</span></div><p class="tiny muted" style="margin:12px 0 0">Event staff access is scoped to this event. Organizer team members can manage all team events.</p></section>
      </aside>
    </div>
  `
}

function statCard(label, value, note, iconName) {
  return `<article class="card stat-card"><div class="stat-top"><span>${escapeHtml(label)}</span><span class="stat-icon">${icon(iconName)}</span></div><div class="stat-value">${escapeHtml(value)}</div><span class="stat-foot">${escapeHtml(note)}</span></article>`
}

function quickLink(iconName, title, detail, screen) {
  return `<button class="quick-link" type="button" data-screen="${escapeHtml(screen)}"><span class="quick-link-icon">${icon(iconName)}</span><span class="quick-link-copy"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(detail)}</span></span>${icon('arrow')}</button>`
}

function field(label, name, type, placeholder, required = '', help = '') {
  const id = `field-${name}`
  if (type === 'textarea') {
    return `<div class="field"><label for="${id}">${escapeHtml(label)}</label><textarea id="${id}" name="${escapeHtml(name)}" placeholder="${escapeHtml(placeholder)}" ${required}></textarea>${help ? `<p class="field-help">${escapeHtml(help)}</p>` : ''}</div>`
  }
  return `<div class="field"><label for="${id}">${escapeHtml(label)}</label><input id="${id}" name="${escapeHtml(name)}" type="${escapeHtml(type)}" placeholder="${escapeHtml(placeholder)}" ${required}>${help ? `<p class="field-help">${escapeHtml(help)}</p>` : ''}</div>`
}

function renderOrganizerSpeeches() {
  return `
    ${pageHeader('Every talk, ready to go.', 'Edit written manuscripts, connect each one to its schedule entry, and assign speakers by name or email.', 'Organizer workspace · Speeches', `<button class="btn btn-secondary" type="button" data-screen="organizer-agenda">${icon('calendar')} Open agenda</button>`)}
    ${statePreview()}
    <div class="card card-pad" style="margin-bottom:13px">
      <div class="row-between"><div><h2 class="section-heading" style="margin:0">Speaker assignment</h2><p class="section-subtitle" style="margin:5px 0 0">Search event staff by name or email to assign a speaker.</p></div><span class="tag">3 agenda items</span></div>
      <span class="tag tag-pink">A network for everyone · 09:30</span>
      <div class="field" style="max-width:470px;margin:14px 0 0"><label for="speaker-search">Assigned to</label><input id="speaker-search" type="search" autocomplete="off" placeholder="Search event staff name or email" value="${escapeHtml(speakerSearch)}"><div class="assignee-list" id="speaker-results" aria-live="polite"></div></div>
      <p class="tiny muted">New speakers can be added by name and email if they are not on the staff list.</p>
    </div>
    <article class="speech-item">
      <div class="speech-header"><div><span class="tag tag-pink">Keynote · 09:30</span><h3 style="margin-top:8px">A network for everyone</h3><p class="small muted" style="margin:5px 0 0">Main stage · Hall A · Dr. Lena Fischer</p></div><button class="btn btn-secondary btn-small" type="button" data-action="edit-agenda">${icon('edit')} Open schedule item</button></div>
      <div class="field" style="margin-top:14px"><label for="speech-script">Speech manuscript</label><textarea id="speech-script" name="script" data-speech-input rows="7">${escapeHtml(savedSpeechScript)}</textarea><p class="field-help">Plain text manuscript · only visible to the event team and assigned speaker.</p></div>
      <div class="row-between"><span class="tiny muted">${escapeHtml(selectedSpeaker?.name ?? 'Dr. Lena Fischer')} · ${escapeHtml(selectedSpeaker?.email ?? 'lena.fischer@telekom.example')}</span><button class="btn btn-primary btn-small" type="button" data-action="save-speech">Save manuscript</button></div>
    </article>
    <article class="speech-item">
      <div class="speech-header"><div><span class="tag">Workshop · 09:45</span><h3 style="margin-top:8px">Designing trusted AI services</h3><p class="small muted" style="margin:5px 0 0">Hall 2 · Assigned to Samira Patel</p></div><button class="btn btn-secondary btn-small" type="button" data-action="edit-agenda">${icon('edit')} Open schedule item</button></div>
      <div class="script-preview" style="margin-top:12px">${escapeHtml(savedSpeechScript.split('\\n')[0])} The workshop explores practical tools for building trust into everyday AI services.</div>
      <button class="inline-link" type="button" style="margin-top:10px" data-action="edit-speech">Edit manuscript ${icon('arrow')}</button>
    </article>
    <article class="speech-item">
      <div class="speech-header"><div><span class="tag">Talk · 10:45</span><h3 style="margin-top:8px">From ideas to resilient systems</h3><p class="small muted" style="margin:5px 0 0">Studio 4 · Jordan Lee</p></div><button class="btn btn-secondary btn-small" type="button" data-action="edit-agenda">${icon('edit')} Open schedule item</button></div>
      <div class="script-preview" style="margin-top:12px">A practical look at the small system choices that help digital services stay reliable when the unexpected happens.</div>
    </article>
  `
}

function renderAttendance() {
  const checkinsToday = 186 + checkedInAttendees.size - 1
  const people = [
    { id: 'maria', name: 'Maria Schneider', email: 'maria.schneider@example.com', reg: 'TTF-0418', status: 'Checked in', initials: 'MS' },
    { id: 'daniel', name: 'Daniel Kim', email: 'daniel.kim@example.com', reg: 'TTF-0419', status: 'Registered', initials: 'DK' },
    { id: 'amina', name: 'Amina Okafor', email: 'amina.okafor@example.com', reg: 'TTF-0420', status: 'Registered', initials: 'AO' },
  ]
  return `
    ${pageHeader('A smooth welcome starts here.', 'Scan a pass or find a registered attendee and check them in. Check-in never changes their session plan.', 'Organizer workspace · Attendance', `<button class="btn btn-primary" type="button" data-action="scan-pass">${icon('ticket')} Scan pass</button>`)}
    ${statePreview()}
    <div class="grid grid-three">
      ${statCard('Registered', '247', 'Event registrations', 'users')}
      ${statCard('Checked in', String(checkinsToday), 'Ready to welcome', 'check')}
      ${statCard('Not arrived', String(247 - checkinsToday), 'Expected today', 'clock')}
    </div>
    <section class="card card-pad" style="margin-top:14px">
      <div class="row-between" style="flex-wrap:wrap"><div><h2 class="section-heading" style="margin:0">Attendee check-in</h2><p class="section-subtitle" style="margin:5px 0 0">Search by attendee name, email, or registration ID.</p></div><div class="tag tag-green">${checkedInAttendees.size} checked in</div></div>
      <div class="filter-bar" style="margin-top:14px"><label class="search-control">${icon('search')}<input type="search" placeholder="Search attendees…" aria-label="Search attendees" data-attendee-search value="${escapeHtml(attendeeSearch)}" /></label><div class="filter-row"><button class="filter-chip" aria-pressed="${attendanceFilter === 'all'}" type="button" data-action="attendance-filter" data-filter="all">All</button><button class="filter-chip" aria-pressed="${attendanceFilter === 'registered'}" type="button" data-action="attendance-filter" data-filter="registered">Not checked in</button></div></div>
      <div class="table-wrap"><table class="data-table"><thead><tr><th>Attendee</th><th>Registration</th><th>Status</th><th></th></tr></thead><tbody>${people.filter((person) => {
        const checked = checkedInAttendees.has(person.id)
        const matchesStatus = attendanceFilter === 'all' || !checked
        const matchesSearch = `${person.name} ${person.email} ${person.reg}`.toLowerCase().includes(attendeeSearch.toLowerCase())
        return matchesStatus && matchesSearch
      }).map((person) => {
        const checked = checkedInAttendees.has(person.id)
        return `<tr data-attendance-status="${checked ? 'checked-in' : 'registered'}" data-attendee-search-text="${escapeHtml(`${person.name} ${person.email} ${person.reg}`.toLowerCase())}"><td><span class="table-person"><span class="table-avatar">${escapeHtml(person.initials)}</span><span><strong class="table-primary">${escapeHtml(person.name)}</strong><br><span class="tiny muted">${escapeHtml(person.email)}</span></span></span></td><td>${escapeHtml(person.reg)}</td><td><span class="tag ${checked ? 'tag-green' : 'tag-amber'}">${checked ? 'Checked in' : 'Registered'}</span></td><td><button class="btn ${checked ? 'btn-danger' : 'btn-secondary'} btn-small" type="button" data-action="${checked ? 'undo-checkin' : 'checkin'}" data-id="${person.id}">${checked ? 'Undo' : 'Check in'}</button></td></tr>`
      }).join('')}</tbody></table></div>
    </section>
  `
}

function renderOrganizerQuestions() {
  return `
    ${pageHeader('Keep the conversation moving.', 'Answer attendee questions privately, or share a helpful reply with the whole event.', 'Organizer workspace · Questions')}
    ${statePreview()}
    <div class="filter-bar"><div class="filter-row"><button class="filter-chip" aria-pressed="${questionFilter === 'all'}" type="button" data-action="question-filter" data-filter="all">All questions · ${attendeeQuestions.length}</button><button class="filter-chip" aria-pressed="${questionFilter === 'open'}" type="button" data-action="question-filter" data-filter="open">Needs reply · ${attendeeQuestions.filter((question) => !question.answered).length}</button><button class="filter-chip" aria-pressed="${questionFilter === 'answered'}" type="button" data-action="question-filter" data-filter="answered">Answered · ${attendeeQuestions.filter((question) => question.answered).length}</button></div><label class="search-control">${icon('search')}<input type="search" placeholder="Search questions…" aria-label="Search questions" data-question-search value="${escapeHtml(questionSearch)}" /></label></div>
    ${attendeeQuestions.filter((question) => (questionFilter === 'all' || (questionFilter === 'open' ? !question.answered : question.answered)) && question.question.toLowerCase().includes(questionSearch.toLowerCase())).map((question) => `
      <article class="card question-card" data-question-search-text="${escapeHtml(question.question.toLowerCase())}"><div class="row-between"><h3>${escapeHtml(question.question)}</h3><span class="tag ${question.answered ? 'tag-green' : 'tag-amber'}">${question.answered ? 'Answered' : 'Needs reply'}</span></div><div class="question-meta"><span>${escapeHtml(question.person)}</span><span>·</span><span>${escapeHtml(question.time)}</span><span>·</span><span>Private to organizers</span></div>${question.answered ? `<div class="question-answer">${escapeHtml(question.answer)}</div>` : `<form data-form="organizer-answer" data-id="${escapeHtml(question.id)}" style="margin-top:12px"><div class="field" style="margin-bottom:8px"><label class="field-label" for="answer-${escapeHtml(question.id)}">Reply privately</label><textarea id="answer-${escapeHtml(question.id)}" name="answer" rows="2" placeholder="Write a helpful response…"></textarea></div><label class="field-check" style="margin-bottom:10px"><input type="checkbox" name="public" /><span>Share this reply as an event update</span></label><button class="btn btn-secondary btn-small" type="submit">Send reply ${icon('arrow')}</button></form>`}</article>
    `).join('')}
  `
}

function renderAnnouncements() {
  return `
    ${pageHeader('One clear update, right on time.', 'Send a pop-up announcement to attendees. Email and optional web push can keep everyone in the loop.', 'Organizer workspace · Announcements')}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <form class="card form-card" data-form="announcement">
        <h2>Compose announcement</h2>
        ${field('Announcement title', 'title', 'text', 'e.g. Room change for the next session', 'required')}
        ${field('Message', 'message', 'textarea', 'Write a clear, concise update…', 'required')}
        <div class="field"><label for="audience">Audience</label><select id="audience" name="audience"><option>All registered attendees</option><option>Attendees with this session in their plan</option><option>Event staff only</option></select><p class="field-help">Recipients are based on event registration and personal plans.</p></div>
        <div class="section-label" style="margin-top:17px">Delivery channels</div>
        <label class="settings-row"><span class="settings-row-copy"><strong>Email</strong><span>Included for every announcement</span></span><span class="tag tag-green">Default on</span></label>
        <label class="settings-row"><span class="settings-row-copy"><strong>Web push</strong><span>For attendees who opted in</span></span><button class="switch" type="button" role="switch" aria-checked="false" aria-label="Include web push" data-action="toggle-switch"></button></label>
        <div class="row-between" style="margin-top:15px"><span class="tiny muted">Changes and cancellations are sent immediately.</span><button class="btn btn-primary" type="submit">${icon('send')} Send announcement</button></div>
      </form>
      <aside class="stack">
        <section class="card card-pad"><div class="row-between"><h2 class="section-heading" style="margin:0">Attendee preview</h2><span class="tag tag-pink">Pop-up</span></div><p class="section-subtitle" style="margin-top:6px">A lightweight alert appears over the event experience.</p><div class="popup-notification"><span class="announcement-icon">${icon('bell')}</span><div style="flex:1"><h3>Room update · Hall 2</h3><p>The 10:30 workshop has moved to Hall 2. Your plan is up to date.</p><span class="tiny muted">Just now · Telekom Events Team</span></div></div></section>
        <section class="card card-pad"><h2 class="section-heading">Recent announcements</h2><div class="note-row"><span class="note-icon">${icon('bell')}</span><div class="note-copy"><h3>Room update · Workshop 1</h3><p>Sent to all attendees · 12 min ago</p></div><span class="tag tag-green">Sent</span></div><div class="note-row"><span class="note-icon">${icon('bell')}</span><div class="note-copy"><h3>Welcome to the event</h3><p>Sent yesterday · 247 recipients</p></div><span class="tag tag-green">Sent</span></div></section>
      </aside>
    </div>
  `
}

function renderTasks() {
  return `
    ${pageHeader('The team is in sync.', 'Track the tasks that make event day feel effortless. Each task has one assignee.', 'Organizer workspace · Staff tasks', `<button class="btn btn-primary" type="button" data-screen="new-task">${icon('plus')} Create task</button>`)}
    ${statePreview()}
    <div class="filter-bar"><div class="filter-row"><button class="filter-chip" aria-pressed="${taskFilter === 'all'}" type="button" data-action="task-filter" data-filter="all">All tasks · ${taskItems.length}</button><button class="filter-chip" aria-pressed="${taskFilter === 'open'}" type="button" data-action="task-filter" data-filter="open">Open · ${taskItems.length - completedTasks.size}</button><button class="filter-chip" aria-pressed="${taskFilter === 'done'}" type="button" data-action="task-filter" data-filter="done">Done · ${completedTasks.size}</button></div><button class="btn btn-secondary btn-small" type="button" data-action="task-sort">${icon('sliders')} Due date</button></div>
    <section class="card card-pad">
      <div class="row-between"><h2 class="section-heading" style="margin:0">Event-day tasks</h2><span class="tiny muted">Today · Event staff</span></div>
      ${taskItems.filter((task) => taskFilter === 'all' || (taskFilter === 'open' ? !completedTasks.has(task.id) : completedTasks.has(task.id))).map((task) => {
        const done = completedTasks.has(task.id)
        return `<div class="task-row"><input class="task-check" type="checkbox" aria-label="Mark ${escapeHtml(task.title)} complete" data-action="task-toggle" data-id="${task.id}" ${done ? 'checked' : ''}><span class="task-copy"><strong>${escapeHtml(task.title)}</strong><span>Assigned to ${escapeHtml(task.owner)} · Due ${escapeHtml(task.due)}</span></span><span class="tag ${done ? 'tag-green' : task.status === 'In progress' ? 'tag-amber' : ''}">${done ? 'Done' : escapeHtml(task.status)}</span></div>`
      }).join('')}
    </section>
    <p class="tiny muted" style="margin-top:11px">Every task has one assignee. Access is limited to the organizer team and event staff.</p>
  `
}

function renderNewTask() {
  return `
    ${pageHeader('Give the next detail an owner.', 'Create one clear task and assign it to a member of this event team.', 'Organizer workspace · New task', `<button class="btn btn-secondary" type="button" data-screen="tasks">${icon('list')} All tasks</button>`)}
    ${statePreview()}
    <form class="card form-card" style="max-width:800px" data-form="new-task">
      <h2>Task details</h2>
      ${field('Task title', 'title', 'text', 'e.g. Prepare speaker green room', 'required')}
      ${field('Description', 'description', 'textarea', 'Add context, a location, or a checklist…')}
      <div class="form-grid">
        <div class="field"><label for="task-assignee">Assigned to</label><select id="task-assignee" name="assignee" required><option value="">Choose one team member</option>${staffMembers.map((member) => `<option>${escapeHtml(member.name)}</option>`).join('')}</select></div>
        <div class="field"><label for="task-due">Due date and time</label><input id="task-due" name="due" type="datetime-local" value="2026-06-18T08:30" required></div>
      </div>
      <div class="field"><label for="task-status">Status</label><select id="task-status" name="status"><option>To do</option><option>In progress</option><option>Blocked</option></select></div>
      <div class="row-between"><span class="tiny muted">One assignee per task.</span><button class="btn btn-primary" type="submit">Create task ${icon('check')}</button></div>
    </form>
  `
}

function renderEventDetails(isNew = false) {
  return `
    ${pageHeader(isNew ? 'Give your event a place to begin.' : 'Keep the event details current.', isNew ? 'Create a clear, welcoming home for the people coming together.' : 'Update the public event details and publishing status.', isNew ? 'Organizer workspace · Create event' : 'Organizer workspace · Edit event', `<button class="btn btn-secondary" type="button" data-screen="organizer-overview">${icon('arrow')} Back to overview</button>`)}
    ${statePreview()}
    <form class="card form-card" style="max-width:900px" data-form="event-details">
      <div class="row-between"><h2>Event details</h2><span class="tag tag-green">${isNew ? 'New draft' : 'Published'}</span></div>
      ${field('Event title', 'title', 'text', isNew ? 'Give your event a name' : 'Telekom Tech Forum', 'required')}
      ${field('Short description', 'description', 'textarea', 'What will attendees experience?', 'required')}
      <div class="form-grid">
        <div class="field"><label for="event-start">Start date and time</label><input id="event-start" name="startAt" type="datetime-local" value="${eventStartInput}" required></div>
        <div class="field"><label for="event-end">End date and time</label><input id="event-end" name="endAt" type="datetime-local" value="${eventEndInput}" required></div>
      </div>
      <div class="form-grid">
        ${field('Venue', 'venue', 'text', 'Venue name', 'required')}
        ${field('Address', 'address', 'text', 'Street, city, postal code', 'required')}
      </div>
      <div class="field"><label for="event-status">Status</label><select id="event-status" name="status"><option>Draft</option><option selected>Published</option><option>Cancelled</option></select><p class="field-help">The event phase is derived from the event start and end times.</p></div>
      <div class="row-between"><span class="tiny muted">Your changes will be reflected on the public event page.</span><button class="btn btn-primary" type="submit">${isNew ? 'Create event' : 'Save changes'} ${icon('check')}</button></div>
    </form>
  `
}

function renderSettings() {
  return `
    ${pageHeader('The right people, in the right place.', 'Manage the event team and event status. Team roles stay distinct and easy to understand.', 'Organizer workspace · Settings')}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <section class="card card-pad">
        <div class="row-between"><div><h2 class="section-heading" style="margin:0">Event team</h2><p class="section-subtitle" style="margin:5px 0 0">Team members can help run this event.</p></div><button class="btn btn-primary btn-small" type="button" data-action="invite-staff">${icon('plus')} Invite staff</button></div>
        <div class="note-row"><span class="table-avatar">AM</span><div class="note-copy"><h3>Alex Morgan</h3><p>alex.morgan@example.com · Organizer</p></div><span class="tag tag-pink">You</span></div>
        <div class="note-row"><span class="table-avatar">MS</span><div class="note-copy"><h3>Maria Schneider</h3><p>maria.schneider@telekom.example</p></div><span class="tag">Organizer</span></div>
        <div class="note-row"><span class="table-avatar">JL</span><div class="note-copy"><h3>Jordan Lee</h3><p>jordan.lee@telekom.example</p></div><span class="tag">Event staff</span></div>
        <div class="note-row"><span class="table-avatar">SP</span><div class="note-copy"><h3>Samira Patel</h3><p>samira.patel@telekom.example</p></div><span class="tag">Event staff</span></div>
      </section>
      <aside class="stack">
        <section class="card card-pad"><h2 class="section-heading">Event status</h2><p class="body-copy">Set whether the event is a draft, published, or cancelled. Upcoming, live, and ended are based on event times.</p><div class="field" style="margin-top:12px"><label for="status-change">Status</label><select id="status-change"><option>Published</option><option>Draft</option><option>Cancelled</option></select></div><button class="btn btn-secondary btn-block" type="button" data-action="save-status">Save status</button></section>
        <section class="card card-pad"><span class="tag tag-pink">${icon('lock')} Access model</span><h2 class="section-heading" style="margin-top:12px">Team vs. event staff</h2><p class="body-copy">Organizers belong to the team and can manage its events. Event staff receive access to this event only.</p></section>
      </aside>
    </div>
  `
}

function renderProfile() {
  return `
    ${pageHeader('A space that feels like yours.', 'Manage your personal details, language, calendar, and event notifications.', 'Your profile')}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <div class="stack">
        <section class="card profile-hero"><span class="profile-avatar">AM</span><div style="flex:1"><h2>Alex Morgan</h2><p>alex.morgan@example.com · Attendee</p></div><button class="btn btn-secondary btn-small" type="button" data-action="edit-profile">Edit profile</button></section>
        <section class="card card-pad"><h2 class="section-heading">Personal details</h2>
          <div class="settings-row"><span class="settings-row-copy"><strong>Name</strong><span>Alex Morgan</span></span><button class="inline-link" type="button" data-action="edit-profile">Edit</button></div>
          <div class="settings-row"><span class="settings-row-copy"><strong>Company</strong><span>Independent</span></span><button class="inline-link" type="button" data-action="edit-profile">Edit</button></div>
          <div class="settings-row"><span class="settings-row-copy"><strong>Language</strong><span>English</span></span><button class="inline-link" type="button" data-action="edit-profile">Change</button></div>
          <div class="settings-row"><span class="settings-row-copy"><strong>Time zone</strong><span>Detected from your device · Europe/Berlin for this event</span></span><span class="tag">Automatic</span></div>
        </section>
      </div>
      <aside class="stack">
        <section class="card card-pad"><h2 class="section-heading">Notifications</h2><div class="settings-row"><span class="settings-row-copy"><strong>Email updates</strong><span>Event changes and important news</span></span><button class="switch" type="button" role="switch" aria-checked="true" aria-label="Email updates"></button></div><div class="settings-row"><span class="settings-row-copy"><strong>Web push</strong><span>Optional reminders for your plan</span></span><button class="switch" type="button" role="switch" aria-checked="${profilePushEnabled}" aria-label="Web push notifications" data-action="toggle-push"></button></div></section>
        <section class="card card-pad"><h2 class="section-heading">Calendar</h2><p class="body-copy">Export your personal agenda to the calendar you already use.</p><button class="btn btn-secondary btn-block" type="button" data-action="export-schedule">${icon('download')} Calendar settings</button></section>
        <button class="btn btn-danger btn-block" type="button" data-action="signout">Sign out</button>
      </aside>
    </div>
  `
}

function renderNotes(folder = false) {
  const shown = folder ? notes.filter((note) => note.folder === activeNoteFolder) : notes
  return `
    ${pageHeader(folder ? activeNoteFolder : 'Your notes, your context.', folder ? 'Private notes from this event and conversations you want to remember.' : 'Keep personal follow-ups and ideas close, across your events.', folder ? 'Personal space · Folder' : 'Personal space · Notes', `<button class="btn btn-primary" type="button" data-action="new-note">${icon('plus')} New note</button>`)}
    ${statePreview()}
    <div class="grid grid-main-aside">
      <section class="card card-pad">
        <div class="filter-bar"><div class="filter-row">${noteFolders.map((folderName) => `<button class="filter-chip" aria-pressed="${activeNoteFolder === folderName}" type="button" data-action="note-folder" data-folder="${escapeHtml(folderName)}">${escapeHtml(folderName)} · ${notes.filter((note) => note.folder === folderName).length}</button>`).join('')}</div><button class="btn btn-secondary btn-small" type="button" data-action="new-folder">${icon('plus')} New folder</button></div>
        ${shown.length ? shown.map((note) => `<article class="note-row"><span class="note-icon">${icon('file')}</span><div class="note-copy"><h3>${escapeHtml(note.title)}</h3><p>${escapeHtml(note.body)}</p><span class="tiny muted">${escapeHtml(note.date)} · Private</span></div><div class="row"><button class="icon-action" type="button" aria-label="Move note up" data-action="move-note" data-title="${escapeHtml(note.title)}" data-direction="up">↑</button><button class="icon-action" type="button" aria-label="Move note down" data-action="move-note" data-title="${escapeHtml(note.title)}" data-direction="down">↓</button><button class="icon-action" type="button" aria-label="Edit note" data-action="edit-note" data-title="${escapeHtml(note.title)}">${icon('edit')}</button><button class="icon-action" type="button" aria-label="Delete note" data-action="delete-note" data-title="${escapeHtml(note.title)}">${icon('close')}</button></div></article>`).join('') : `<div class="empty-state"><span class="empty-state-icon">${icon('folder')}</span><h3>This folder is ready for a note.</h3><p>Add a private thought or follow-up to keep it close.</p><button class="btn btn-primary btn-small" type="button" data-action="new-note">${icon('plus')} New note</button></div>`}
        <p class="tiny muted" style="margin:12px 0 0">${folder ? 'This note folder is private to you.' : 'Your notes are private to you. No shared access is enabled by default.'}</p>
      </section>
      <aside class="stack">
        <section class="card card-pad"><span class="tag tag-pink">${icon('lock')} Private by default</span><h2 class="section-heading" style="margin-top:12px">Make the follow-up count.</h2><p class="body-copy">Save a conversation, a useful link, or a next step while it is still fresh.</p></section>
        <button class="quick-link" type="button" data-screen="event-overview"><span class="quick-link-icon">${icon('compass')}</span><span class="quick-link-copy"><strong>Back to your event</strong><span>Keep the day moving</span></span>${icon('arrow')}</button>
      </aside>
    </div>
  `
}

function renderInvitation() {
  return `
    ${pageHeader('Join the event team.', 'You’ve been invited to help run Telekom Tech Forum. Review the event and choose how to respond.', 'Team invitation')}
    ${statePreview()}
    <section class="card card-pad" style="max-width:660px">
      <div class="row"><span class="profile-avatar" style="width:46px;height:46px;border-radius:14px">T</span><div><span class="tag tag-pink">Event staff invitation</span><h2 class="section-heading" style="margin:9px 0 4px">Telekom Tech Forum</h2><p class="small muted" style="margin:0">Invited by Maria Schneider · Organizer</p></div></div>
      <div class="divider"></div>
      <div class="grid grid-two"><div class="meta-copy"><strong>Event date</strong><span>${escapeHtml(eventDate)}</span></div><div class="meta-copy"><strong>Event access</strong><span>This event only</span></div></div>
      <p class="body-copy" style="margin-top:15px">As event staff, you can help with assigned tasks and event-day coordination. This invitation does not grant access to other team events.</p>
      <div class="row" style="margin-top:16px"><button class="btn btn-primary" type="button" data-action="accept-invitation">Accept invitation ${icon('check')}</button><button class="btn btn-secondary" type="button" data-action="decline-invitation">Decline</button></div>
    </section>
  `
}

function renderCurrentScreen() {
  const renderers = {
    home: renderHome,
    auth: renderAuth,
    join: renderJoin,
    'event-overview': renderEventOverview,
    now: renderNow,
    schedule: renderSchedule,
    'attendee-speeches': renderAttendeeSpeeches,
    updates: renderUpdates,
    pass: renderPass,
    feedback: renderFeedback,
    questions: renderQuestions,
    expectations: renderExpectations,
    'organizer-overview': renderOrganizerOverview,
    'create-event': () => renderEventDetails(true),
    'edit-event': () => renderEventDetails(false),
    'organizer-agenda': () => renderSchedule(true),
    'organizer-speeches': renderOrganizerSpeeches,
    attendance: renderAttendance,
    'organizer-questions': renderOrganizerQuestions,
    announcements: renderAnnouncements,
    tasks: renderTasks,
    'new-task': renderNewTask,
    settings: renderSettings,
    profile: renderProfile,
    notes: () => renderNotes(false),
    folder: () => renderNotes(true),
    invitation: renderInvitation,
  }
  return renderers[currentScreen]?.() ?? renderHome()
}

function render() {
  if (!screenById.has(currentScreen)) currentScreen = 'home'
  const select = $('#screen-select')
  if (select) {
    if (!select.options.length) select.innerHTML = renderScreenOptions()
    select.value = currentScreen
  }
  const stateSelect = $('#state-select')
  const options = allowedStates[currentScreen] ?? ['default', 'error', 'success']
  if (!options.includes(currentState)) currentState = 'default'
  if (stateSelect) {
    stateSelect.innerHTML = options.map((state) => `<option value="${state}">${stateOptions[state]}</option>`).join('')
    stateSelect.value = currentState
  }
  $('#sidebar-navigation').innerHTML = renderSidebar()
  $('#breadcrumbs').innerHTML = renderBreadcrumbs()
  $('#event-date-label').textContent = eventDate
  $('#screen-content').innerHTML = `<div class="screen-enter">${renderCurrentScreen()}</div>`
  $('#mobile-tabbar').innerHTML = renderMobileTabs()
  $('#app-preview').dataset.viewport = mobileViewport ? 'mobile' : 'desktop'
  $('#viewport-toggle').setAttribute('aria-label', mobileViewport ? 'Switch to desktop preview' : 'Switch to mobile preview')
  $('#viewport-toggle').title = mobileViewport ? 'Switch to desktop' : 'Switch to mobile'
  if (currentScreen === 'organizer-speeches') renderSpeakerMatches(speakerSearch)
}

function setScreen(id) {
  if (!screenById.has(id)) return
  currentScreen = id
  currentState = 'default'
  history.replaceState(null, '', `#${id}`)
  closeModal()
  render()
  persistViewState()
  $('#screen-content').focus({ preventScroll: true })
}

function showToast(title, message, tone = 'success') {
  const toast = document.createElement('div')
  toast.className = 'toast'
  toast.setAttribute('role', tone === 'error' ? 'alert' : 'status')
  toast.innerHTML = `<span class="toast-icon">${icon(tone === 'error' ? 'alert' : 'check')}</span><span class="toast-copy"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(message)}</span></span>`
  $('#toast-region').append(toast)
  window.setTimeout(() => toast.remove(), 4200)
}

function openModal(title, content, footer = '') {
  $('#overlay-root').innerHTML = `
    <div class="modal-backdrop" data-action="backdrop-close">
      <section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <header class="modal-header"><div><h2 id="modal-title">${escapeHtml(title)}</h2></div><button class="close-button" type="button" aria-label="Close dialog" data-action="close-modal">${icon('close')}</button></header>
        <div class="modal-body">${content}</div>
        ${footer ? `<footer class="modal-footer">${footer}</footer>` : ''}
      </section>
    </div>
  `
  $('button, input, select, textarea', $('#overlay-root'))?.focus()
}

function closeModal() {
  $('#overlay-root').innerHTML = ''
}

function persistViewState() {
  const state = {
    screenId: currentScreen,
    screenState: currentState,
  }
  const save = stateWriteQueue.catch(() => {}).then(async () => {
    const response = await fetch('/state', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(state),
    })
    if (!response.ok) throw new Error(`Saving this view failed (HTTP ${response.status}).`)
  })
  stateWriteQueue = save
  void save.catch((error) => {
    const message = error instanceof Error ? error.message : 'The view could not be saved.'
    showToast('View not saved', message, 'error')
  })
}

async function restoreViewState() {
  const response = await fetch('/state')
  if (!response.ok) throw new Error(`Restoring this view failed (HTTP ${response.status}).`)
  const state = await response.json()
  if (
    !screenById.has(state.screenId)
    || !allowedStates[state.screenId]?.includes(state.screenState)
  ) {
    throw new Error('The saved prototype view is invalid.')
  }

  currentScreen = state.screenId
  currentState = state.screenState
  history.replaceState(null, '', `#${currentScreen}`)
  render()
}

function exportModal() {
  openModal('Take your plan with you.', '<p class="body-copy">Export the sessions in your personal plan to a calendar file or a simple schedule PDF.</p><div class="stack" style="margin-top:14px"><button class="quick-link" type="button" data-action="export-ics"><span class="quick-link-icon">' + icon('calendar') + '</span><span class="quick-link-copy"><strong>Calendar file (.ics)</strong><span>Add your plan to your calendar app</span></span>' + icon('arrow') + '</button><button class="quick-link" type="button" data-action="export-pdf"><span class="quick-link-icon">' + icon('download') + '</span><span class="quick-link-copy"><strong>Schedule PDF</strong><span>Save or print a compact day plan</span></span>' + icon('arrow') + '</button></div>')
}

function renderSpeakerMatches(query) {
  const results = $('#speaker-results')
  if (!results) return
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    results.innerHTML = '<span class="tiny muted">Start typing a name or email to find event staff.</span>'
    return
  }
  const matches = staffMembers.filter((member) => `${member.name} ${member.email}`.toLowerCase().includes(normalized))
  results.innerHTML = matches.length
    ? matches.map((member) => `<button class="assignee-option" type="button" data-action="assign-speaker" data-name="${escapeHtml(member.name)}" data-email="${escapeHtml(member.email)}"><span class="speaker-avatar">${escapeHtml(member.initials)}</span><span><strong>${escapeHtml(member.name)}</strong><small>${escapeHtml(member.email)} · ${escapeHtml(member.role)}</small></span></button>`).join('')
    : `<div class="row-between"><span class="tiny muted">No staff match. Add this speaker by name and email.</span><button class="btn btn-secondary btn-small" type="button" data-action="add-speaker">Add speaker</button></div>`
}

function handleAction(button) {
  const action = button.dataset.action
  const id = button.dataset.id
  if (action === 'auth-mode') {
    authMode = button.dataset.mode
    authStep = 'email'
    render()
  } else if (action === 'forgot-password') {
    authStep = 'reset'
    render()
  } else if (action === 'auth-back') {
    authStep = 'email'
    render()
  } else if (action === 'resend-code') {
    showToast('Code sent', 'A new sign-in code has been requested.')
  } else if (action === 'toggle-registration') {
    registered = !registered
    showToast(registered ? 'You’re registered' : 'Registration cancelled', registered ? 'Your event pass is ready.' : 'Your registration has been cancelled.')
    render()
  } else if (action === 'add-plan') {
    const session = scheduleSessions().find((item) => item.id === id)
    const conflicting = session?.overlap ? [...agendaSelections].find((selection) => scheduleSessions().find((item) => item.id === selection)?.overlap) : null
    if (conflicting && !agendaSelections.has(id)) {
      const current = scheduleSessions().find((item) => item.id === conflicting)
      openModal('These sessions overlap.', `<p class="body-copy"><strong>${escapeHtml(current?.title ?? 'Your selected session')}</strong> overlaps with <strong>${escapeHtml(session.title)}</strong>. Your plan is personal, so you can choose which one to keep. No seat is reserved.</p>`, `<button class="btn btn-secondary" type="button" data-action="close-modal">Keep current</button><button class="btn btn-primary" type="button" data-action="resolve-conflict" data-id="${escapeHtml(id)}">Replace in my plan</button>`)
    } else {
      agendaSelections.add(id)
      showToast('Added to your plan', 'Your personal schedule has been updated.')
      render()
    }
  } else if (action === 'remove-plan') {
    agendaSelections.delete(id)
    showToast('Removed from your plan', 'Your personal schedule has been updated.')
    render()
  } else if (action === 'resolve-conflict') {
    const session = scheduleSessions().find((item) => item.id === id)
    for (const selection of [...agendaSelections]) {
      const selected = scheduleSessions().find((item) => item.id === selection)
      if (session?.overlap && selected?.overlap) agendaSelections.delete(selection)
    }
    agendaSelections.add(id)
    closeModal()
    showToast('Plan updated', 'The overlapping session was replaced in your personal plan.')
    render()
  } else if (action === 'set-day') {
    activeDay = button.dataset.day
    render()
  } else if (action === 'set-track') {
    activeTrack = button.dataset.track
    render()
  } else if (action === 'reset-filters') {
    activeDay = 'Day 1'
    activeTrack = 'All tracks'
    render()
  } else if (action === 'export-schedule') {
    exportModal()
  } else if (action === 'export-ics') {
    closeModal()
    showToast('Calendar file ready', 'Your personal plan is ready to add to your calendar.')
  } else if (action === 'export-pdf') {
    closeModal()
    showToast('Schedule PDF ready', 'Your personal plan is ready to print or save.')
  } else if (action === 'open-announcement') {
    openModal('Room update · Your plan is current', `<div class="popup-notification"><span class="announcement-icon">${icon('bell')}</span><div><h3>The 10:30 workshop has moved to Hall 2.</h3><p>Your personal schedule reflects the change. See you there.</p><span class="tiny muted">Just now · Telekom Events Team</span></div></div>`, `<button class="btn btn-secondary" type="button" data-action="close-modal">Close</button><button class="btn btn-primary" type="button" data-action="screen-from-modal" data-screen="schedule">View my plan ${icon('arrow')}</button>`)
  } else if (action === 'dismiss-announcement') {
    announcementPopupSeen = true
    render()
  } else if (action === 'rating') {
    if (button.dataset.type === 'event') eventRating = Number(button.dataset.rating)
    else organizerRating = Number(button.dataset.rating)
    render()
  } else if (action === 'toggle-script') {
    const card = button.closest('[data-speech-card]')
    const details = $('details', card)
    details.open = !details.open
    button.textContent = details.open ? 'Hide script' : 'Read script'
  } else if (action === 'save-speech') {
    const script = $('[data-speech-input]')?.value ?? ''
    savedSpeechScript = script
    showToast('Manuscript saved', 'The written speech has been updated.')
  } else if (action === 'edit-speech') {
    setScreen('organizer-speeches')
  } else if (action === 'assign-speaker') {
    selectedSpeaker = { name: button.dataset.name, email: button.dataset.email }
    showToast('Speaker assigned', `${selectedSpeaker.name} is now linked to the schedule item.`)
    render()
  } else if (action === 'add-speaker') {
    openModal('Add a speaker', `<form data-form="add-speaker">${field('Speaker name', 'name', 'text', 'Full name', 'required')}${field('Email address', 'email', 'email', 'name@example.com', 'required')}<button class="btn btn-primary" type="submit">Add speaker</button></form>`)
  } else if (action === 'edit-agenda') {
    openModal('Edit schedule item', `<p class="body-copy">Update the session title, time, room, track, and description from the event agenda.</p><button class="btn btn-primary" type="button" data-action="screen-from-modal" data-screen="organizer-agenda">Open agenda editor ${icon('arrow')}</button>`)
  } else if (action === 'add-agenda') {
    openModal('Add a schedule item', `<form data-form="add-agenda">${field('Session title', 'title', 'text', 'Add a session title', 'required')}<div class="form-grid">${field('Start time', 'start', 'time', '09:00', 'required')}${field('End time', 'end', 'time', '09:45', 'required')}</div>${field('Room', 'room', 'text', 'Choose a room')}${field('Description', 'description', 'textarea', 'A short description')}</form>`, '<button class="btn btn-secondary" type="button" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="button" data-action="submit-modal" data-form="add-agenda">Add to agenda</button>')
  } else if (action === 'scan-pass') {
    openModal('Check in with a QR pass', `<div class="empty-state"><span class="empty-state-icon">${icon('ticket')}</span><h3>Ready to scan</h3><p>Camera access is not requested in this design prototype. Use attendee search or try the demo check-in below.</p><button class="btn btn-primary btn-small" type="button" data-action="checkin" data-id="daniel">Check in demo attendee</button></div>`)
  } else if (action === 'checkin') {
    checkedInAttendees.add(id)
    closeModal()
    showToast('Attendee checked in', 'Check-in recorded. Their personal session plan was not changed.')
    render()
  } else if (action === 'undo-checkin') {
    checkedInAttendees.delete(id)
    showToast('Check-in undone', 'The attendee is marked as registered again.')
    render()
  } else if (action === 'task-toggle') {
    if (completedTasks.has(id)) completedTasks.delete(id)
    else completedTasks.add(id)
    render()
  } else if (action === 'invite-staff') {
    openModal('Invite event staff', `<form data-form="invite-staff">${field('Email address', 'email', 'email', 'teammate@example.com', 'required')}<p class="field-help">This invitation grants access to this event only.</p><button class="btn btn-primary" type="submit">Send invitation ${icon('arrow')}</button></form>`)
  } else if (action === 'save-status') {
    showToast('Event status saved', 'The event status has been updated.')
  } else if (action === 'toggle-switch') {
    button.setAttribute('aria-checked', button.getAttribute('aria-checked') !== 'true')
  } else if (action === 'toggle-push') {
    profilePushEnabled = !profilePushEnabled
    showToast(profilePushEnabled ? 'Push enabled' : 'Push disabled', profilePushEnabled ? 'You can receive optional plan reminders.' : 'You will no longer receive web push reminders.')
    render()
  } else if (action === 'edit-profile') {
    openModal('Edit your profile', `<form data-form="profile">${field('Name', 'name', 'text', 'Alex Morgan', 'required')}${field('Company', 'company', 'text', 'Company or organization') }<div class="field"><label for="profile-language">Language</label><select id="profile-language" name="language"><option>English</option><option>Slovak</option><option>Russian</option></select></div><button class="btn btn-primary" type="submit">Save profile</button></form>`)
  } else if (action === 'signout') {
    openModal('Sign out of your account?', '<p class="body-copy">Your personal plan and notes will stay with your account. You can sign in again any time.</p>', '<button class="btn btn-secondary" type="button" data-action="close-modal">Stay signed in</button><button class="btn btn-primary" type="button" data-action="confirm-signout">Sign out</button>')
  } else if (action === 'confirm-signout') {
    closeModal()
    setScreen('auth')
    showToast('Signed out', 'You can sign in again when you’re ready.')
  } else if (action === 'new-note') {
    openModal('Create a private note', `<form data-form="new-note">${field('Title', 'title', 'text', 'What do you want to remember?', 'required')}${field('Note', 'body', 'textarea', 'Add your context or next step…', 'required')}<div class="field"><label for="note-folder">Folder</label><select id="note-folder" name="folder">${noteFolders.map((folderName) => `<option ${folderName === activeNoteFolder ? 'selected' : ''}>${escapeHtml(folderName)}</option>`).join('')}</select></div><button class="btn btn-primary" type="submit">Save note</button></form>`)
  } else if (action === 'new-folder') {
    openModal('Create a notes folder', `<form data-form="new-folder">${field('Folder name', 'name', 'text', 'e.g. People to follow up with', 'required')}<button class="btn btn-primary" type="submit">Create folder</button></form>`)
  } else if (action === 'note-folder') {
    activeNoteFolder = button.dataset.folder
    currentScreen = 'folder'
    history.replaceState(null, '', '#folder')
    render()
    persistViewState()
  } else if (action === 'edit-note') {
    const note = notes.find((item) => item.title === button.dataset.title)
    if (note) {
      openModal('Edit note', `<form data-form="edit-note" data-original-title="${escapeHtml(note.title)}"><div class="field"><label for="edit-note-title">Title</label><input id="edit-note-title" name="title" value="${escapeHtml(note.title)}" required></div><div class="field"><label for="edit-note-body">Note</label><textarea id="edit-note-body" name="body" required>${escapeHtml(note.body)}</textarea></div><button class="btn btn-primary" type="submit">Save note</button></form>`)
    }
  } else if (action === 'move-note') {
    const note = notes.find((item) => item.title === button.dataset.title)
    const folderNotes = notes.filter((item) => item.folder === note?.folder)
    const index = folderNotes.indexOf(note)
    const target = folderNotes[button.dataset.direction === 'up' ? index - 1 : index + 1]
    if (note && target) {
      const currentIndex = notes.indexOf(note)
      const targetIndex = notes.indexOf(target)
      ;[notes[currentIndex], notes[targetIndex]] = [notes[targetIndex], notes[currentIndex]]
    }
    render()
  } else if (action === 'delete-note') {
    openModal('Delete this note?', `<p class="body-copy">“${escapeHtml(button.dataset.title)}” will be removed from your private notes.</p>`, `<button class="btn btn-secondary" type="button" data-action="close-modal">Keep note</button><button class="btn btn-danger" type="button" data-action="confirm-delete-note" data-title="${escapeHtml(button.dataset.title)}">Delete note</button>`)
  } else if (action === 'confirm-delete-note') {
    const index = notes.findIndex((item) => item.title === button.dataset.title)
    if (index >= 0) notes.splice(index, 1)
    closeModal()
    render()
    showToast('Note deleted', 'The private note has been removed.')
  } else if (action === 'accept-invitation') {
    showToast('Invitation accepted', 'You now have event staff access to Telekom Tech Forum.')
    setScreen('organizer-overview')
  } else if (action === 'decline-invitation') {
    showToast('Invitation declined', 'The organizer has been notified.')
    setScreen('home')
  } else if (action === 'export-pass' || action === 'download-pass') {
    showToast('Pass ready', 'Your demo pass is ready to save. This pattern is not scannable.')
  } else if (action === 'retry') {
    currentState = 'loading'
    render()
    persistViewState()
    window.setTimeout(() => {
      currentState = 'default'
      render()
      persistViewState()
      showToast('You’re back online', 'The latest event information is ready.')
    }, 850)
  } else if (action === 'state-empty-cta') {
    currentState = 'default'
    render()
    persistViewState()
  } else if (action === 'toast') {
    showToast(button.dataset.title ?? 'Done', button.dataset.message ?? 'Your changes have been saved.')
  } else if (action === 'screen-from-modal') {
    setScreen(button.dataset.screen)
  } else if (action === 'submit-modal') {
    $(`#overlay-root form[data-form="${button.dataset.form}"]`)?.requestSubmit()
  } else if (action === 'close-modal') {
    closeModal()
  } else if (action === 'backdrop-close' && event.target === button) {
    closeModal()
  } else if (action === 'event-options') {
    openModal('Telekom Tech Forum', '<p class="body-copy">Use this prototype to explore attendee and organizer views for the same event.</p><div class="stack"><button class="quick-link" data-screen="event-overview" type="button"><span class="quick-link-copy"><strong>Attendee view</strong><span>Public event information and personal plan</span></span>' + icon('arrow') + '</button><button class="quick-link" data-screen="organizer-overview" type="button"><span class="quick-link-copy"><strong>Organizer workspace</strong><span>Event and team tools</span></span>' + icon('arrow') + '</button></div>')
  } else if (action === 'speech-filter') {
    speechFilter = button.dataset.filter
    render()
  } else if (action === 'update-filter') {
    updateFilter = button.dataset.filter
    render()
  } else if (action === 'attendance-filter') {
    attendanceFilter = button.dataset.filter
    render()
  } else if (action === 'question-filter') {
    questionFilter = button.dataset.filter
    render()
  } else if (action === 'task-filter') {
    taskFilter = button.dataset.filter
    render()
  } else if (action === 'task-sort') {
    taskItems.reverse()
    render()
  }
}

function formValue(form, name) {
  const value = new FormData(form).get(name)
  return typeof value === 'string' ? value.trim() : ''
}

function handleSubmit(form) {
  const formType = form.dataset.form
  if (formType === 'auth-email') {
    authStep = 'code'
    render()
    showToast('Check your email', 'An 8-digit sign-in code has been sent.')
  } else if (formType === 'auth-password' || formType === 'auth-code') {
    setScreen('profile')
    showToast('Welcome back', 'You are signed in to your event space.')
  } else if (formType === 'reset-password') {
    closeModal()
    authStep = 'email'
    showToast('If that email is registered, a reset code is on its way.', 'Check your inbox for the next step.')
  } else if (formType === 'join-event') {
    registered = true
    setScreen('event-overview')
    showToast('Event found', 'You can now review the event and complete registration.')
  } else if (formType === 'feedback') {
    if (!eventRating || !organizerRating) {
      showToast('Add both ratings', 'Rate the event and organizer before sending feedback.', 'error')
      return
    }
    showToast('Thanks for your feedback', 'Your ratings have been shared with the event organizers.')
  } else if (formType === 'attendee-question') {
    const questionText = formValue(form, 'question')
    if (questionText) attendeeQuestions.unshift({ id: `q${Date.now()}`, question: questionText, person: form.elements.anonymous.checked ? 'Anonymous' : 'Alex M.', time: 'Just now', answered: false })
    form.reset()
    showToast('Question sent privately', 'The organizer team will see your message.')
    render()
  } else if (formType === 'expectations') {
    showToast('Your goals are saved', 'Only you can see these personal notes.')
  } else if (formType === 'announcement') {
    showToast('Announcement sent', 'Attendees will receive a pop-up and an email update.')
    form.reset()
  } else if (formType === 'new-task') {
    const title = formValue(form, 'title')
    if (title) taskItems.unshift({ id: `task-${Date.now()}`, title, owner: formValue(form, 'assignee'), due: formValue(form, 'due') || 'Today', status: 'To do' })
    setScreen('tasks')
    showToast('Task created', 'The task has one assignee and is ready for the team.')
  } else if (formType === 'event-details') {
    const newEvent = currentScreen === 'create-event'
    setScreen(newEvent ? 'organizer-overview' : 'event-overview')
    showToast(newEvent ? 'Event created' : 'Event details saved', 'The public event page reflects your changes.')
  } else if (formType === 'organizer-answer') {
    const question = attendeeQuestions.find((item) => item.id === form.dataset.id)
    if (question) {
      question.answered = true
      question.answer = formValue(form, 'answer')
    }
    showToast('Reply sent', form.elements.public.checked ? 'Your reply was sent and shared as an event update.' : 'Your reply was sent privately.')
    render()
  } else if (formType === 'profile') {
    closeModal()
    showToast('Profile saved', 'Your personal details are up to date.')
  } else if (formType === 'new-note') {
    const title = formValue(form, 'title')
    const body = formValue(form, 'body')
    const folder = formValue(form, 'folder') || 'Field notes'
    if (title && body) notes.unshift({ title, body, folder, date: 'Just now' })
    closeModal()
    activeNoteFolder = folder
    currentScreen = folder === 'Field notes' ? 'folder' : 'folder'
    history.replaceState(null, '', '#folder')
    render()
    persistViewState()
    showToast('Note saved', 'Your private note is ready in its folder.')
  } else if (formType === 'new-folder') {
    const name = formValue(form, 'name')
    if (name && noteFolders.includes(name)) {
      showToast('Folder already exists', 'Choose a different folder name.', 'error')
      return
    }
    if (name) noteFolders.push(name)
    closeModal()
    if (name) {
      activeNoteFolder = name
      currentScreen = 'folder'
      history.replaceState(null, '', '#folder')
      render()
      persistViewState()
    }
    showToast('Folder created', 'Your new private notes folder is ready.')
  } else if (formType === 'edit-note') {
    const note = notes.find((item) => item.title === form.dataset.originalTitle)
    if (note) {
      note.title = formValue(form, 'title')
      note.body = formValue(form, 'body')
    }
    closeModal()
    render()
    showToast('Note updated', 'Your changes have been saved.')
  } else if (formType === 'invite-staff') {
    closeModal()
    showToast('Invitation sent', 'The invitation grants access to this event only.')
  } else if (formType === 'add-speaker') {
    selectedSpeaker = { name: formValue(form, 'name'), email: formValue(form, 'email') }
    closeModal()
    showToast('Speaker added', `${selectedSpeaker.name} is linked to the schedule item.`)
    render()
  } else if (formType === 'add-agenda') {
    closeModal()
    showToast('Agenda item added', 'The event schedule has been updated.')
  }
}

document.addEventListener('click', (event) => {
  const screenButton = event.target.closest('[data-screen]')
  if (screenButton) {
    event.preventDefault()
    setScreen(screenButton.dataset.screen)
    return
  }
  const actionButton = event.target.closest('[data-action]')
  if (actionButton) handleAction(actionButton)
})

window.setInterval(() => {
  $$('[data-countdown]').forEach((element) => {
    element.textContent = countdownLabel()
  })
}, 60_000)

document.addEventListener('submit', (event) => {
  const form = event.target.closest('form[data-form]')
  if (!form) return
  event.preventDefault()
  handleSubmit(form)
})

document.addEventListener('input', (event) => {
  if (event.target.id === 'speaker-search') renderSpeakerMatches(event.target.value)
  if (event.target.matches('[data-attendee-search]')) {
    attendeeSearch = event.target.value.trim().toLowerCase()
    $$('[data-attendee-search-text]').forEach((row) => {
      row.hidden = !row.dataset.attendeeSearchText.includes(attendeeSearch)
    })
  }
  if (event.target.matches('[data-question-search]')) {
    questionSearch = event.target.value.trim().toLowerCase()
    $$('.question-card[data-question-search-text]').forEach((card) => {
      card.hidden = !card.dataset.questionSearchText.includes(questionSearch)
    })
  }
  if (event.target.matches('.code-inputs input')) {
    const inputs = $$('.code-inputs input')
    const index = inputs.indexOf(event.target)
    if (event.target.value && index < inputs.length - 1) inputs[index + 1].focus()
  }
})

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeModal()
  if (event.key === 'Enter' && event.target.matches('.code-inputs input')) {
    event.preventDefault()
    $('form[data-form="auth-code"]')?.requestSubmit()
  }
})

$('#screen-select').addEventListener('change', (event) => setScreen(event.target.value))
$('#state-select').addEventListener('change', (event) => {
  currentState = event.target.value
  render()
  persistViewState()
})
$('#viewport-toggle').addEventListener('click', () => {
  mobileViewport = !mobileViewport
  render()
})
$('#gallery-open').addEventListener('click', () => {
  const content = `<div class="gallery-grid">${screenGroups.map((group) => `<h3 class="gallery-group-title">${escapeHtml(group)}</h3>${screens.filter((screen) => screen.group === group).map((screen) => `<button class="gallery-item" type="button" data-screen="${escapeHtml(screen.id)}" ${screen.id === currentScreen ? 'aria-current="page"' : ''}>${icon(screen.icon)}<span>${escapeHtml(screen.title)}</span></button>`).join('')}`).join('')}</div>`
  openModal('Explore all screens', '<p class="body-copy">Every existing app route is represented here. Choose a screen, then use its controls to follow the flow.</p>' + content)
})

void restoreViewState().catch((error) => {
  render()
  const message = error instanceof Error ? error.message : 'Saved prototype view could not be restored.'
  showToast('Saved view unavailable', message, 'error')
})
