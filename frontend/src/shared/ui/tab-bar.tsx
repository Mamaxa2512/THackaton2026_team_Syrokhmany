import {
  Bell,
  Calendar,
  CheckSquare,
  Clock,
  FileText,
  Folder,
  Home,
  Info,
  LayoutGrid,
  Mic,
  MessageCircle,
  Pencil,
  QrCode,
  Send,
  Settings,
  Star,
  Ticket,
  User,
  type LucideIcon,
} from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { cn } from '@/shared/lib/cn'

export type TabBarRole = 'global' | 'attendee' | 'organizer'

export interface TabBarItem {
  key: string
  label: string
  to: string
  icon: LucideIcon
}

function getTabItems(role: TabBarRole, eventSlug?: string): TabBarItem[] {
  if (role === 'global') {
    return [
      { key: 'home', label: 'Home', to: '/', icon: Home },
      { key: 'notes', label: 'Notes', to: '/notes', icon: Folder },
      { key: 'profile', label: 'Profile', to: '/profile', icon: User },
    ]
  }

  const slug = eventSlug ?? 'telekom-dev-day'

  if (role === 'attendee') {
    return [
      { key: 'info', label: 'Info', to: `/events/${slug}`, icon: Info },
      {
        key: 'schedule',
        label: 'Schedule',
        to: `/events/${slug}/schedule`,
        icon: Calendar,
      },
      { key: 'now', label: 'Now', to: `/events/${slug}/now`, icon: Clock },
      {
        key: 'updates',
        label: 'Updates',
        to: `/events/${slug}/updates`,
        icon: Bell,
      },
      { key: 'pass', label: 'Pass', to: `/events/${slug}/pass`, icon: QrCode },
    ]
  }

  return [
    {
      key: 'overview',
      label: 'Overview',
      to: `/organizer/events/${slug}`,
      icon: LayoutGrid,
    },
    {
      key: 'edit',
      label: 'Edit',
      to: `/organizer/events/${slug}/edit`,
      icon: Pencil,
    },
    {
      key: 'send',
      label: 'Send',
      to: `/organizer/events/${slug}/send`,
      icon: Send,
    },
    {
      key: 'tasks',
      label: 'Tasks',
      to: `/organizer/events/${slug}/tasks`,
      icon: CheckSquare,
    },
    {
      key: 'settings',
      label: 'Settings',
      to: `/organizer/events/${slug}/settings`,
      icon: Settings,
    },
  ]
}

function getDesktopSections(role: TabBarRole, eventSlug?: string) {
  const accountItems: TabBarItem[] = [
    { key: 'home', label: 'Home', to: '/', icon: Home },
    { key: 'notes', label: 'Notes', to: '/notes', icon: Folder },
    { key: 'profile', label: 'Profile', to: '/profile', icon: User },
  ]

  if (role === 'global') {
    return [
      {
        label: 'Discover & account',
        items: [
          ...accountItems,
          { key: 'join', label: 'Join an event', to: '/join', icon: Ticket },
        ],
      },
    ]
  }

  const slug = eventSlug ?? 'telekom-dev-day'
  if (role === 'attendee') {
    return [
      { label: 'Discover & account', items: accountItems },
      {
        label: 'Attendee event',
        items: [
          ...getTabItems('attendee', slug),
          { key: 'speeches', label: 'Speeches', to: `/events/${slug}/speeches`, icon: Mic },
          { key: 'feedback', label: 'Feedback', to: `/events/${slug}/feedback`, icon: Star },
          { key: 'questions', label: 'Report issue', to: `/events/${slug}/questions`, icon: MessageCircle },
          { key: 'expectations', label: 'My goals', to: `/events/${slug}/expectations`, icon: FileText },
        ],
      },
    ]
  }

  return [
    { label: 'Discover & account', items: accountItems },
    {
      label: 'Organizer event',
      items: [
        ...getTabItems('organizer', slug).filter(
          (item) => item.key !== 'tasks',
        ),
        { key: 'agenda', label: 'Agenda', to: `/organizer/events/${slug}/agenda`, icon: Calendar },
        { key: 'speeches', label: 'Speeches', to: `/organizer/events/${slug}/speeches`, icon: Mic },
        { key: 'attendance', label: 'Attendance', to: `/organizer/events/${slug}/attendance`, icon: User },
        { key: 'questions', label: 'Issue reports', to: `/organizer/events/${slug}/questions`, icon: MessageCircle },
        { key: 'tasks', label: 'Tasks', to: `/organizer/events/${slug}/tasks`, icon: CheckSquare },
      ],
    },
  ]
}

export interface TabBarProps {
  role: TabBarRole
  activeKey: string | null
  eventSlug?: string
  placement?: 'bottom' | 'top'
}

export function TabBar({
  role,
  activeKey,
  eventSlug,
  placement = 'bottom',
}: TabBarProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const items = getTabItems(role, eventSlug)

  if (placement === 'top') {
    const sections = getDesktopSections(role, eventSlug)
    return (
      <nav
        aria-label="Desktop navigation"
        className="glass-panel sticky top-0 hidden h-dvh w-[232px] shrink-0 flex-col border-y-0 border-l-0 border-r border-black/[0.06] bg-white/85 md:flex"
      >
        <button
          type="button"
          onClick={() => navigate('/')}
          className="flex min-h-[76px] items-center gap-3 border-b border-black/[0.06] px-5 text-left"
        >
          <span className="inline-flex h-10 w-10 items-center justify-center rounded-[12px] bg-primary text-[21px] font-bold text-white shadow-sm">
            T
          </span>
          <span className="grid">
            <strong className="text-[14px] tracking-tight text-foreground">
              telekom <span className="text-primary">events</span>
            </strong>
            <span className="text-[10px] text-muted-foreground">Event experience</span>
          </span>
        </button>

        <div className="min-h-0 flex-1 overflow-y-auto px-3 py-4">
          {sections.map((section) => (
            <section key={section.label} className="mb-5">
              <h2 className="mb-2 px-2 text-[9px] font-bold tracking-[0.14em] text-muted-foreground uppercase">
                {section.label}
              </h2>
              <ul className="grid gap-1">
                {section.items.map((item) => {
                  const Icon = item.icon
                  const active =
                    activeKey === item.key || location.pathname === item.to
                  return (
                    <li key={item.key}>
                      <button
                        type="button"
                        onClick={() => navigate(item.to)}
                        aria-current={active ? 'page' : undefined}
                        className={cn(
                          'flex min-h-9 w-full cursor-pointer items-center gap-2.5 rounded-[10px] px-2.5 text-left text-[12px] transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                          active
                            ? 'bg-primary-soft font-semibold text-primary'
                            : 'font-medium text-muted-foreground hover:bg-black/[0.04] hover:text-foreground',
                        )}
                      >
                        <Icon className="h-4 w-4 shrink-0" strokeWidth={active ? 2.1 : 1.8} />
                        <span className="truncate">{item.label}</span>
                      </button>
                    </li>
                  )
                })}
              </ul>
            </section>
          ))}
        </div>

        <div className="border-t border-black/[0.06] px-4 py-3 text-[11px] text-muted-foreground">
          Designed for every event moment
        </div>
      </nav>
    )
  }

  return (
    <nav
      aria-label="Primary navigation"
      className="pb-safe fixed inset-x-0 bottom-0 z-30 border-t border-black/[0.06] bg-white/78 shadow-[0_-6px_24px_rgba(20,20,22,0.05)] backdrop-blur-xl md:hidden"
    >
      <ul
        className={cn(
          'mx-auto grid max-w-[430px] pt-2',
          items.length === 3 ? 'grid-cols-3' : 'grid-cols-5',
        )}
      >
        {items.map((item) => {
          const Icon = item.icon
          const active = activeKey === item.key
          return (
            <li key={item.key}>
              <button
                type="button"
                onClick={() => navigate(item.to)}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'flex min-h-[54px] w-full cursor-pointer flex-col items-center justify-center gap-1 px-1 text-[12px] transition-all active:scale-95 focus-visible:outline-2 focus-visible:outline-ring',
                  active
                    ? 'font-semibold text-primary'
                    : 'font-normal text-muted-foreground hover:text-foreground',
                )}
              >
                <Icon
                  className="h-6 w-6"
                  strokeWidth={active ? 2.1 : 1.7}
                  aria-hidden="true"
                />
                <span className="leading-none">{item.label}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
