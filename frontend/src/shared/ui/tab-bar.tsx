import {
  Bell,
  Calendar,
  CheckSquare,
  Clock,
  Folder,
  Home,
  Info,
  LayoutGrid,
  Pencil,
  QrCode,
  Send,
  Settings,
  User,
  type LucideIcon,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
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
  const items = getTabItems(role, eventSlug)

  if (placement === 'top') {
    return (
      <nav
        aria-label="Desktop navigation"
        className="hidden border-b border-black/[0.05] bg-white/75 backdrop-blur-xl md:block"
      >
        <div className="mx-auto flex max-w-3xl items-center gap-1 px-4 py-1.5">
          {items.map((item) => {
            const Icon = item.icon
            const active = activeKey === item.key
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => navigate(item.to)}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-xl px-3.5 text-sm transition-all active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-ring',
                  active
                    ? 'bg-primary-soft font-semibold text-primary'
                    : 'font-medium text-muted-foreground hover:bg-black/[0.04] hover:text-foreground',
                )}
              >
                <Icon className="h-4 w-4" strokeWidth={active ? 2.2 : 1.8} />
                <span>{item.label}</span>
              </button>
            )
          })}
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
