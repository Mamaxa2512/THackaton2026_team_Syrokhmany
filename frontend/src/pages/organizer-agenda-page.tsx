import { CalendarDays, Clock3, Mic, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import type { AgendaItemType, SessionFormat, SessionStatus } from '@/entities/domain'
import {
  useCreateAgendaItem,
  useEventDetail,
  useManagedAgenda,
} from '@/features/events/use-events'
import type { AgendaItemCreatePayload } from '@/shared/api/agenda'
import { ApiError } from '@/shared/api/client'
import { useTranslation } from '@/shared/i18n'
import { dateTimeLocalToIso, formatDateTimeRange } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

const AGENDA_TYPES: Array<{ value: AgendaItemType; label: string }> = [
  { value: 'SESSION', label: 'Session' },
  { value: 'MAIN_PROGRAM', label: 'Main program' },
  { value: 'BREAK', label: 'Break' },
  { value: 'LOGISTICS', label: 'Logistics' },
  { value: 'NETWORKING', label: 'Networking' },
]

const SESSION_FORMATS: Array<{ value: SessionFormat; label: string }> = [
  { value: 'TALK', label: 'Talk' },
  { value: 'WORKSHOP', label: 'Workshop' },
  { value: 'PANEL', label: 'Panel' },
  { value: 'ROUNDTABLE', label: 'Roundtable' },
  { value: 'COMPETITION', label: 'Competition' },
  { value: 'OTHER', label: 'Other' },
]

const SCHEDULED: SessionStatus = 'SCHEDULED'

export function OrganizerAgendaPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const t = useTranslation()
  const { showToast } = useToast()
  const { data: event, isPending: eventPending, isError: eventError } =
    useEventDetail(slug)
  const agendaQuery = useManagedAgenda(event?.id)
  const createMutation = useCreateAgendaItem(event?.id, slug)

  const [title, setTitle] = useState('')
  const [type, setType] = useState<AgendaItemType>('SESSION')
  const [startAt, setStartAt] = useState('')
  const [endAt, setEndAt] = useState('')
  const [description, setDescription] = useState('')
  const [format, setFormat] = useState<SessionFormat>('TALK')

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!event) return

    try {
      const startIso = dateTimeLocalToIso(startAt, event.timezone)
      const endIso = dateTimeLocalToIso(endAt, event.timezone)
      if (new Date(endIso) <= new Date(startIso)) {
        showToast('End time must be after start time.', 'error')
        return
      }

      const payload: AgendaItemCreatePayload = {
        title: title.trim(),
        type,
        order: agendaQuery.data?.length ?? 0,
        timeSlot: {
          startAt: startIso,
          endAt: endIso,
          timezone: event.timezone,
        },
        ...(type === 'SESSION'
          ? {
              session: {
                ...(description.trim() ? { description: description.trim() } : {}),
                format,
                status: SCHEDULED,
                language: event.defaultLanguage,
              },
            }
          : {}),
      }

      await createMutation.mutateAsync(payload)
      setTitle('')
      setDescription('')
      setStartAt('')
      setEndAt('')
      showToast('Added to the event schedule.', 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : error instanceof RangeError
            ? error.message
            : 'Could not add this schedule item.',
        'error',
      )
    }
  }

  if (eventPending) {
    return (
      <ScreenLayout headerVariant="back" title="Event schedule">
        <div className="mt-4 h-40 animate-pulse rounded-[16px] bg-surface" />
      </ScreenLayout>
    )
  }

  if (eventError || !event) {
    return (
      <ScreenLayout headerVariant="back" title="Event schedule">
        <p role="alert" className="mt-4 rounded-[14px] bg-surface p-4 text-sm">
          Could not load this event or you do not have permission to manage it.
        </p>
      </ScreenLayout>
    )
  }

  const agenda = agendaQuery.data ?? []

  return (
    <ScreenLayout
      headerVariant="back"
      title="Event schedule"
      tabRole="organizer"
      eventSlug={event.slug}
    >
      <div className="space-y-5 pt-2">
        <header>
          <h2 className="text-[24px] font-bold text-foreground">
            Build the agenda
          </h2>
          <p className="mt-1 text-[14px] text-muted-foreground">{event.title}</p>
          <p className="mt-1 text-[12px] text-muted-foreground">
            Times use the event timezone: {event.timezone}.
          </p>
        </header>

        <Button
          variant="secondary"
          fullWidth
          onClick={() =>
            navigate(`/organizer/events/${event.slug}/speeches`)
          }
        >
          <Mic className="mr-2 h-4 w-4" aria-hidden="true" />
          {t.eventSpeeches.open}
        </Button>

        {event.status === 'CANCELLED' ? (
          <p role="alert" className="rounded-[14px] bg-surface p-4 text-sm">
            Cancelled events cannot be edited.
          </p>
        ) : (
          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-[18px] border border-black/[0.045] bg-surface p-4"
          >
            <Input
              label="Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              maxLength={200}
              required
              placeholder="Opening keynote"
            />

            <label className="block space-y-1.5 text-[13px] font-medium text-muted-foreground">
              <span>Agenda item type</span>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as AgendaItemType)}
                className="flex min-h-[48px] w-full rounded-[12px] border border-input-border bg-surface/90 px-4 py-3 text-[15px] text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              >
                {AGENDA_TYPES.map((itemType) => (
                  <option key={itemType.value} value={itemType.value}>
                    {itemType.label}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid gap-3 sm:grid-cols-2">
              <Input
                label="Starts"
                type="datetime-local"
                value={startAt}
                onChange={(e) => setStartAt(e.target.value)}
                required
              />
              <Input
                label="Ends"
                type="datetime-local"
                value={endAt}
                onChange={(e) => setEndAt(e.target.value)}
                required
              />
            </div>

            {type === 'SESSION' && (
              <>
                <label className="block space-y-1.5 text-[13px] font-medium text-muted-foreground">
                  <span>Session format</span>
                  <select
                    value={format}
                    onChange={(e) => setFormat(e.target.value as SessionFormat)}
                    className="flex min-h-[48px] w-full rounded-[12px] border border-input-border bg-surface/90 px-4 py-3 text-[15px] text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                  >
                    {SESSION_FORMATS.map((sessionFormat) => (
                      <option key={sessionFormat.value} value={sessionFormat.value}>
                        {sessionFormat.label}
                      </option>
                    ))}
                  </select>
                </label>
                <Textarea
                  label="Description (optional)"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={3}
                  maxLength={10000}
                  placeholder="What attendees will learn or do"
                />
              </>
            )}

            <Button
              type="submit"
              variant="primary"
              fullWidth
              disabled={
                !title.trim() ||
                !startAt ||
                !endAt ||
                createMutation.isPending
              }
            >
              <Plus className="mr-2 h-4 w-4" aria-hidden="true" />
              {createMutation.isPending ? 'Adding...' : 'Add to schedule'}
            </Button>
          </form>
        )}

        <section aria-label="Current event agenda" className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-[18px] font-bold text-foreground">
              Scheduled items
            </h3>
            <span className="text-[13px] text-muted-foreground">
              {agenda.length} {agenda.length === 1 ? 'item' : 'items'}
            </span>
          </div>

          {agendaQuery.isPending ? (
            <div className="h-24 animate-pulse rounded-[16px] bg-surface" />
          ) : agendaQuery.isError ? (
            <p role="alert" className="rounded-[14px] bg-surface p-4 text-sm">
              {agendaQuery.error instanceof ApiError
                ? agendaQuery.error.message
                : 'Could not load the event agenda.'}
            </p>
          ) : agenda.length === 0 ? (
            <p className="rounded-[14px] bg-surface p-4 text-[14px] text-muted-foreground">
              No items yet. Add the first session or schedule entry above.
            </p>
          ) : (
            <ul className="space-y-3">
              {agenda.map((item) => (
                <li
                  key={item.id}
                  className="rounded-[16px] border border-black/[0.045] bg-surface p-4"
                >
                  <div className="flex items-start gap-3">
                    <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[11px] bg-primary-soft text-primary">
                      <CalendarDays className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h4 className="font-semibold text-foreground">
                          {item.title}
                        </h4>
                        <span className="rounded-full bg-background px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
                          {item.type.replaceAll('_', ' ').toLowerCase()}
                        </span>
                      </div>
                      <p className="mt-1 flex items-center gap-1.5 text-[13px] text-muted-foreground">
                        <Clock3 className="h-3.5 w-3.5" aria-hidden="true" />
                        {formatDateTimeRange(
                          item.timeSlot.startAt,
                          item.timeSlot.endAt,
                          item.timeSlot.timezone,
                        )}
                      </p>
                      {item.description && (
                        <p className="mt-2 text-[14px] text-muted-foreground">
                          {item.description}
                        </p>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <Button
          variant="secondary"
          fullWidth
          onClick={() => navigate(`/events/${event.slug}/schedule`)}
        >
          Preview attendee schedule
        </Button>
      </div>
    </ScreenLayout>
  )
}
