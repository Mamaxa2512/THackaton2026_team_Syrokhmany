import { AlertCircle, Check, Eye } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useEventDetail, useEventTasks } from '@/features/events/use-events'
import { getEventPhase } from '@/shared/lib/date'
import { RoleBadge } from '@/shared/ui/role-badge'
import { ScreenLayout } from '@/shared/ui/screen-layout'

export function OrganizerOverviewPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { data: event, isPending } = useEventDetail(slug)
  const { data: tasks = [] } = useEventTasks(slug)
  const [nowMs] = useState(() => Date.now())

  if (isPending || !event) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Overview"
        tabRole="organizer"
        activeTab="overview"
        eventSlug={slug}
      >
        <div className="space-y-4 pt-2">
          <div className="h-[190px] animate-pulse rounded-[18px] bg-surface" />
          <div className="grid grid-cols-3 gap-2.5">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-[88px] animate-pulse rounded-[16px] bg-surface"
              />
            ))}
          </div>
        </div>
      </ScreenLayout>
    )
  }

  const openTasks = tasks.filter((t) => t.status !== 'DONE')
  const overdueOrBlocked = tasks.filter(
    (t) =>
      t.status === 'BLOCKED' ||
      (t.status !== 'DONE' &&
        t.dueAt !== null &&
        new Date(t.dueAt).getTime() < nowMs),
  )
  const hasDescription = Boolean(event.description.trim())
  const hasVenue = Boolean(event.venue?.name)
  const hasKeynoteSpeaker = event.agenda.some(
    (item) =>
      item.type === 'MAIN_PROGRAM' && (item.speakers?.length ?? 0) > 0,
  )

  const checklist = [
    {
      id: 'desc',
      ok: hasDescription,
      label: hasDescription
        ? 'Description and cover added'
        : 'Add event description and cover',
      to: `/organizer/events/${event.slug}/edit`,
    },
    {
      id: 'venue',
      ok: hasVenue,
      label: hasVenue ? 'Venue and map added' : 'Venue location not set',
      to: `/organizer/events/${event.slug}/edit`,
    },
    {
      id: 'keynote',
      ok: hasKeynoteSpeaker && event.status === 'PUBLISHED' && overdueOrBlocked.length === 0,
      label:
        hasKeynoteSpeaker && overdueOrBlocked.length === 0
          ? 'Keynote speaker confirmed'
          : 'Keynote speaker not assigned',
      to: `/organizer/events/${event.slug}/edit`,
    },
    {
      id: 'tasks',
      ok: overdueOrBlocked.length === 0,
      label:
        overdueOrBlocked.length === 0
          ? 'All tasks on track'
          : `${overdueOrBlocked.length} ${overdueOrBlocked.length === 1 ? 'task is' : 'tasks are'} overdue`,
      to: `/organizer/events/${event.slug}/tasks`,
    },
  ]

  const doneCount = checklist.filter((c) => c.ok).length
  const readinessPct = Math.round((doneCount / checklist.length) * 100)
  const phase = getEventPhase(event.startAt, event.endAt)

  const handleAttendeePreview = () => {
    navigate(
      phase === 'live'
        ? `/events/${event.slug}/now`
        : `/events/${event.slug}`,
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title={event.title}
      tabRole="organizer"
      activeTab="overview"
      eventSlug={event.slug}
    >
      <div className="space-y-4 pt-2">
        <div className="flex items-center justify-between gap-2">
          <RoleBadge role="ORGANIZER" />
          <button
            type="button"
            onClick={handleAttendeePreview}
            className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-full bg-surface px-3 text-[12px] font-semibold text-foreground hover:bg-surface-strong"
          >
            <Eye className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            Attendee view
          </button>
        </div>

        <h2 className="text-[30px] leading-none font-bold tracking-tight text-foreground">
          Overview
        </h2>

        <section className="rounded-[18px] bg-surface p-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-[17px] font-bold text-foreground">
              Event readiness
            </h3>
            <span className="text-[17px] font-bold text-primary">
              {readinessPct}%
            </span>
          </div>

          <div
            role="progressbar"
            aria-valuenow={readinessPct}
            aria-valuemin={0}
            aria-valuemax={100}
            className="mt-3 h-2 w-full overflow-hidden rounded-full bg-[#E5E5EA]"
          >
            <div
              className="h-full rounded-full bg-primary transition-all"
              style={{ width: `${readinessPct}%` }}
            />
          </div>

          <ul className="mt-4 space-y-2.5">
            {checklist.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => navigate(item.to)}
                  className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg py-0.5 text-left text-[15px] text-foreground hover:text-primary"
                >
                  {item.ok ? (
                    <Check
                      className="h-4 w-4 shrink-0 text-[#15803D]"
                      strokeWidth={2.6}
                      aria-hidden="true"
                    />
                  ) : (
                    <AlertCircle
                      className="h-4 w-4 shrink-0 text-[#B45309]"
                      strokeWidth={2.4}
                      aria-hidden="true"
                    />
                  )}
                  <span>{item.label}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section
          aria-label="Event metrics"
          className="grid grid-cols-3 gap-2.5"
        >
          <div className="rounded-[16px] bg-surface p-4">
            <p className="text-[26px] leading-none font-bold tracking-tight text-foreground">
              {event.registeredCount ?? '—'}
            </p>
            <p className="mt-1.5 text-[13px] text-muted-foreground">
              registered
            </p>
          </div>
          <div className="rounded-[16px] bg-surface p-4">
            <p className="text-[26px] leading-none font-bold tracking-tight text-foreground">
              {event.inPlansCount ?? '—'}
            </p>
            <p className="mt-1.5 text-[13px] text-muted-foreground">in plans</p>
          </div>
          <button
            type="button"
            onClick={() => navigate(`/organizer/events/${event.slug}/tasks`)}
            className="cursor-pointer rounded-[16px] bg-surface p-4 text-left transition-colors hover:bg-surface-strong/70"
          >
            <p className="text-[26px] leading-none font-bold tracking-tight text-foreground">
              {openTasks.length}
            </p>
            <p className="mt-1.5 text-[13px] text-muted-foreground">
              open tasks
            </p>
          </button>
        </section>

        <p className="pt-1 text-[13px] text-muted-foreground">
          Team, staff and event settings live in{' '}
          <button
            type="button"
            onClick={() => navigate(`/organizer/events/${event.slug}/settings`)}
            className="cursor-pointer font-semibold text-primary hover:underline"
          >
            Settings
          </button>
          .
        </p>
      </div>
    </ScreenLayout>
  )
}
