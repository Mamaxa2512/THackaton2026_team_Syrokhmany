import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import type { AgendaItem } from '@/entities/domain'
import {
  useEventDetail,
  useToggleAgendaSelection,
} from '@/features/events/use-events'
import { doSessionsOverlap } from '@/shared/api/plan'
import { useTranslation } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'
import {
  formatDayChip,
  formatTimeInTimezone,
  getEventCountdown,
  getDayKeyInTimezone,
} from '@/shared/lib/date'
import { buildIcsContent, triggerFileDownload } from '@/shared/lib/export'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SessionCard, type SessionCardState } from '@/shared/ui/session-card'
import { useToast } from '@/shared/ui/toast'

export function EventSchedulePage() {
  const { slug = '' } = useParams()
  const t = useTranslation()
  const { showToast } = useToast()
  const { data: event, isPending } = useEventDetail(slug)
  const toggleMutation = useToggleAgendaSelection(slug)

  const [selectedDayKey, setSelectedDayKey] = useState<string | null>(null)
  const [activeTrackId, setActiveTrackId] = useState<string | null>(null)
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(new Date()), 60_000)
    return () => window.clearInterval(intervalId)
  }, [])

  const dayTabs = useMemo(() => {
    if (!event) return []
    const seen = new Map<string, string>()
    for (const item of event.agenda) {
      const key = getDayKeyInTimezone(item.timeSlot.startAt, event.timezone)
      if (!seen.has(key)) {
        seen.set(key, formatDayChip(item.timeSlot.startAt, event.timezone))
      }
    }
    return [...seen.entries()].map(([key, label]) => ({ key, label }))
  }, [event])

  const effectiveDayKey = selectedDayKey ?? dayTabs[0]?.key ?? null
  const countdown =
    event && event.status !== 'CANCELLED'
      ? getEventCountdown(event.startAt, now)
      : null
  const countdownLabel = countdown
    ? t.eventSchedule.countdown[countdown.unit][
        countdown.count === 1 ? 'one' : 'other'
      ].replace('{count}', String(countdown.count))
    : null

  const groupedByTime = useMemo(() => {
    if (!event) return []
    const itemsForDay = event.agenda
      .filter((item) => {
        if (
          effectiveDayKey &&
          getDayKeyInTimezone(item.timeSlot.startAt, event.timezone) !==
            effectiveDayKey
        ) {
          return false
        }
        if (activeTrackId && item.track?.id !== activeTrackId) {
          return false
        }
        return true
      })
      .sort(
        (a, b) =>
          new Date(a.timeSlot.startAt).getTime() -
            new Date(b.timeSlot.startAt).getTime() || a.order - b.order,
      )

    const groups = new Map<string, AgendaItem[]>()
    for (const item of itemsForDay) {
      const timeLabel = formatTimeInTimezone(
        item.timeSlot.startAt,
        event.timezone,
      )
      const list = groups.get(timeLabel) ?? []
      list.push(item)
      groups.set(timeLabel, list)
    }
    return [...groups.entries()]
  }, [event, effectiveDayKey, activeTrackId])

  if (isPending || !event) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Schedule"
        tabRole="attendee"
        activeTab="schedule"
        eventSlug={slug}
      >
        <div className="space-y-3 pt-2">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-[110px] animate-pulse rounded-[16px] bg-surface"
            />
          ))}
        </div>
      </ScreenLayout>
    )
  }

  const selectedIds = new Set(event.selectedAgendaItemIds)
  const selectedItems = event.agenda.filter((item) => selectedIds.has(item.id))

  const getCardState = (item: AgendaItem): SessionCardState => {
    if (selectedIds.has(item.id)) return 'selected'
    const hasConflictWithSelected = selectedItems.some((selected) =>
      doSessionsOverlap(selected, item),
    )
    if (hasConflictWithSelected) return 'dimmed'
    return 'default'
  }

  const handleToggle = (item: AgendaItem) => {
    const state = getCardState(item)
    toggleMutation.mutate(item.id, {
      onSuccess: () => {
        if (state === 'dimmed') {
          showToast(`Switched plan to "${item.title}"`, 'success')
        }
      },
    })
  }

  const handleDownloadIcs = () => {
    const planItems =
      selectedItems.length > 0 ? selectedItems : event.agenda
    if (planItems.length === 0) {
      showToast('No sessions available to export', 'error')
      return
    }
    const ics = buildIcsContent(event, planItems)
    triggerFileDownload(
      `${event.slug}-my-plan.ics`,
      ics,
      'text/calendar;charset=utf-8',
    )
    showToast(
      `Exported ${planItems.length} session${planItems.length === 1 ? '' : 's'} to .ics`,
      'success',
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Schedule"
      tabRole="attendee"
      activeTab="schedule"
      eventSlug={event.slug}
      bottomAction={
        <Button variant="secondary" fullWidth onClick={handleDownloadIcs}>
          Add my plan to calendar (.ics)
        </Button>
      }
    >
      <div className="space-y-4 pt-2">
        {countdownLabel && (
          <p
            role="status"
            aria-live="polite"
            className="w-fit rounded-full border border-primary/15 bg-primary/5 px-3 py-1.5 text-[13px] font-semibold text-primary"
          >
            {countdownLabel}
          </p>
        )}

        {dayTabs.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            {dayTabs.map((day) => (
              <Chip
                key={day.key}
                active={day.key === effectiveDayKey}
                onClick={() => setSelectedDayKey(day.key)}
              >
                {day.label}
              </Chip>
            ))}
          </div>
        )}

        {event.tracks.length > 0 && (
          <div className="flex flex-wrap items-center gap-4">
            {event.tracks.map((track) => {
              const active = activeTrackId === track.id
              return (
                <button
                  key={track.id}
                  type="button"
                  onClick={() =>
                    setActiveTrackId(active ? null : track.id)
                  }
                  className={cn(
                    'inline-flex cursor-pointer items-center gap-1.5 text-[14px] transition-opacity',
                    activeTrackId && !active
                      ? 'opacity-45'
                      : 'opacity-100',
                    active
                      ? 'font-semibold text-foreground'
                      : 'text-muted-foreground',
                  )}
                >
                  <span
                    aria-hidden="true"
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: track.color }}
                  />
                  <span>{track.name}</span>
                </button>
              )
            })}
          </div>
        )}

        {groupedByTime.length === 0 ? (
          <div className="rounded-[16px] bg-surface p-6 text-center text-[14px] text-muted-foreground">
            No sessions scheduled for this filter yet.
          </div>
        ) : (
          <div className="space-y-3.5">
            {groupedByTime.map(([timeLabel, items]) => (
              <div
                key={timeLabel}
                className="grid grid-cols-[54px_1fr] items-start gap-2.5"
              >
                <span className="pt-1 text-[14px] font-bold text-foreground">
                  {timeLabel}
                </span>
                <div
                  className={cn(
                    'grid gap-2.5',
                    items.length > 1 ? 'grid-cols-2' : 'grid-cols-1',
                  )}
                >
                  {items.map((item) => (
                    <SessionCard
                      key={item.id}
                      item={item}
                      state={getCardState(item)}
                      compact={items.length > 1}
                      onClick={() => handleToggle(item)}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        <p className="pt-1 text-[13px] leading-snug text-muted-foreground">
          Tap a session to keep it in your plan. The overlapping one dims
          automatically.
        </p>
      </div>
    </ScreenLayout>
  )
}
