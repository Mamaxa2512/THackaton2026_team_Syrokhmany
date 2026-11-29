import { CalendarClock, MapPin, Mic, Users, X } from 'lucide-react'
import { useMemo, useState, type FormEvent } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import type { AgendaItem } from '@/entities/domain'
import type { EventStaffMember } from '@/shared/api/event-staff'
import {
  useAssignEventSpeaker,
  useDetachEventSpeaker,
  useEventDetail,
  useEventStaff,
  useEventSpeeches,
  useUpdateAgendaSpeech,
} from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { useTranslation } from '@/shared/i18n'
import { formatDateTimeRange } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

interface SpeechEntryProps {
  item: AgendaItem
  timeZone: string
  canEdit: boolean
  isSaving: boolean
  staff: EventStaffMember[]
  staffLoading: boolean
  staffError: boolean
  isAssigning: boolean
  isRemoving: boolean
  onSave: (sessionId: string, speechText: string) => Promise<boolean>
  onAssign: (
    sessionId: string,
    person: { name: string; email: string },
  ) => Promise<boolean>
  onRemove: (sessionId: string, speakerId: string) => Promise<void>
}

function SpeechEntry({
  item,
  timeZone,
  canEdit,
  isSaving,
  staff,
  staffLoading,
  staffError,
  isAssigning,
  isRemoving,
  onSave,
  onAssign,
  onRemove,
}: SpeechEntryProps) {
  const t = useTranslation()
  const initialText = item.speechText ?? ''
  const [draft, setDraft] = useState(initialText)
  const [staffQuery, setStaffQuery] = useState('')
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [newSpeakerName, setNewSpeakerName] = useState('')
  const [newSpeakerEmail, setNewSpeakerEmail] = useState('')
  const matchingStaff = useMemo(() => {
    const query = staffQuery.trim().toLowerCase()
    if (!query) return []
    return staff.filter(
      (member) =>
        member.name?.toLowerCase().includes(query) ||
        member.email.toLowerCase().includes(query),
    )
  }, [staff, staffQuery])

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (await onSave(item.id, draft)) {
      setDraft(draft.trim() ? draft : '')
    }
  }

  const handleCreateSpeaker = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (
      await onAssign(item.id, {
        name: newSpeakerName.trim(),
        email: newSpeakerEmail.trim(),
      })
    ) {
      setStaffQuery('')
      setShowCreateForm(false)
      setNewSpeakerName('')
      setNewSpeakerEmail('')
    }
  }

  const openCreateForm = () => {
    const query = staffQuery.trim()
    const isEmail = query.includes('@')
    setNewSpeakerName(isEmail ? '' : query)
    setNewSpeakerEmail(isEmail ? query : '')
    setShowCreateForm(true)
  }

  return (
    <li className="card-elevated rounded-[18px] border border-border/70 bg-surface p-4">
      <article className="space-y-4">
        <header>
          <div className="flex items-start gap-3">
            <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-primary-soft text-primary">
              <Mic aria-hidden="true" className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <h3 className="text-[17px] font-bold text-foreground">
                {item.title}
              </h3>
              {item.format && (
                <span className="mt-1 inline-flex rounded-full bg-background px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
                  {t.eventSpeeches.formats[item.format]}
                </span>
              )}
            </div>
          </div>
          {item.description && (
            <p className="mt-3 text-[14px] leading-relaxed text-muted-foreground">
              {item.description}
            </p>
          )}
        </header>

        <section
          aria-label={t.eventSpeeches.scheduleEntry}
          className="rounded-[14px] bg-background/80 p-3"
        >
          <p className="text-[12px] font-semibold text-muted-foreground">
            {t.eventSpeeches.scheduleEntry}
          </p>
          <p className="mt-1 flex items-start gap-2 text-[14px] font-medium text-foreground">
            <CalendarClock
              aria-hidden="true"
              className="mt-0.5 h-4 w-4 shrink-0 text-primary"
            />
            <span>
              {formatDateTimeRange(
                item.timeSlot.startAt,
                item.timeSlot.endAt,
                timeZone,
              )}
            </span>
          </p>
          {(item.room || item.track) && (
            <p className="mt-1 flex items-start gap-2 text-[13px] text-muted-foreground">
              {item.room ? (
                <MapPin
                  aria-hidden="true"
                  className="mt-0.5 h-4 w-4 shrink-0"
                />
              ) : (
                <span className="w-4 shrink-0" />
              )}
              <span>
                {[item.room?.name, item.track?.name]
                  .filter(Boolean)
                  .join(' · ')}
              </span>
            </p>
          )}
        </section>

        <section aria-label={t.eventSpeeches.speakers}>
          <h4 className="flex items-center gap-2 text-[13px] font-semibold text-muted-foreground">
            <Users aria-hidden="true" className="h-4 w-4 text-primary" />
            {t.eventSpeeches.speakers}
          </h4>
          {item.speakers?.length ? (
            <ul className="mt-2 space-y-2">
              {item.speakers.map(({ speaker, role }) => (
                <li
                  key={`${speaker.id}-${role}`}
                  className="rounded-[12px] bg-background/80 px-3 py-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-[14px] font-semibold text-foreground">
                      {speaker.name}
                      <span className="ml-2 text-[12px] font-medium text-primary">
                        {t.eventSpeeches.roles[role]}
                      </span>
                    </p>
                    {canEdit && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="min-h-11 shrink-0 px-3"
                        aria-label={`${t.eventSpeeches.removeSpeaker}: ${speaker.name}`}
                        disabled={isRemoving}
                        onClick={() => void onRemove(item.id, speaker.id)}
                      >
                        <X aria-hidden="true" className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                  {speaker.company && (
                    <p className="mt-0.5 text-[13px] text-muted-foreground">
                      {speaker.company}
                    </p>
                  )}
                  {speaker.bio && (
                    <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">
                      {speaker.bio}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-[13px] text-muted-foreground">
              {t.eventSpeeches.noSpeakers}
            </p>
          )}
          {canEdit && (
            <div className="mt-3 space-y-3 rounded-[14px] bg-background/80 p-3">
              <Input
                label={t.eventSpeeches.searchStaff}
                value={staffQuery}
                onChange={(event) => {
                  setStaffQuery(event.target.value)
                  setShowCreateForm(false)
                }}
                autoComplete="off"
              />
              {staffLoading && (
                <p role="status" className="text-[13px] text-muted-foreground">
                  {t.eventSpeeches.staffLoading}
                </p>
              )}
              {staffError && (
                <p role="alert" className="text-[13px] text-destructive">
                  {t.eventSpeeches.staffError}
                </p>
              )}
              {matchingStaff.length > 0 && (
                <ul
                  aria-label={t.eventSpeeches.searchStaff}
                  className="space-y-2"
                >
                  {matchingStaff.map((member) => (
                    <li key={member.userId}>
                      <Button
                        type="button"
                        variant="outline"
                        fullWidth
                        className="h-auto min-h-11 justify-between py-2 text-left"
                        disabled={isAssigning}
                        onClick={() =>
                          void onAssign(item.id, {
                            name:
                              member.name?.trim() ||
                              member.email.split('@')[0] ||
                              member.email,
                            email: member.email,
                          })
                        }
                      >
                        <span className="min-w-0">
                          <span className="block truncate">
                            {member.name || member.email}
                          </span>
                          <span className="block truncate text-xs font-normal text-muted-foreground">
                            {member.email}
                          </span>
                        </span>
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
              {staffQuery.trim() &&
                !staffLoading &&
                (staffError || matchingStaff.length === 0) && (
                  <div className="space-y-3">
                    {!staffError && (
                      <p className="text-[13px] text-muted-foreground">
                        {t.eventSpeeches.noStaffMatches}
                      </p>
                    )}
                    {!showCreateForm ? (
                      <Button
                        type="button"
                        variant="outline"
                        fullWidth
                        onClick={openCreateForm}
                      >
                        {t.eventSpeeches.addSpeaker}
                      </Button>
                    ) : (
                      <form
                        onSubmit={handleCreateSpeaker}
                        className="space-y-3"
                      >
                        <Input
                          label={t.eventSpeeches.speakerName}
                          value={newSpeakerName}
                          onChange={(event) =>
                            setNewSpeakerName(event.target.value)
                          }
                          required
                          maxLength={200}
                        />
                        <Input
                          type="email"
                          label={t.eventSpeeches.speakerEmail}
                          value={newSpeakerEmail}
                          onChange={(event) =>
                            setNewSpeakerEmail(event.target.value)
                          }
                          required
                        />
                        <Button
                          type="submit"
                          variant="primary"
                          fullWidth
                          disabled={isAssigning}
                        >
                          {isAssigning
                            ? t.eventSpeeches.assigningSpeaker
                            : t.eventSpeeches.assignSpeaker}
                        </Button>
                      </form>
                    )}
                  </div>
                )}
            </div>
          )}
        </section>

        <section
          aria-label={t.eventSpeeches.scriptTitle}
          className="border-t border-black/[0.06] pt-4"
        >
          {canEdit ? (
            <form onSubmit={handleSubmit} className="space-y-3">
              <Textarea
                label={t.eventSpeeches.scriptTitle}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                rows={10}
                maxLength={100000}
                placeholder={t.eventSpeeches.scriptPlaceholder}
              />
              <Button
                type="submit"
                variant="primary"
                fullWidth
                disabled={draft === initialText || isSaving}
              >
                {isSaving
                  ? t.eventSpeeches.savingScript
                  : t.eventSpeeches.saveScript}
              </Button>
            </form>
          ) : (
            <>
              <h4 className="text-[13px] font-semibold text-muted-foreground">
                {t.eventSpeeches.scriptTitle}
              </h4>
              {item.speechText ? (
                <p className="mt-2 whitespace-pre-wrap rounded-[14px] bg-background/80 p-3 text-[14px] leading-relaxed text-foreground">
                  {item.speechText}
                </p>
              ) : (
                <p className="mt-2 text-[13px] text-muted-foreground">
                  {t.eventSpeeches.scriptMissing}
                </p>
              )}
            </>
          )}
        </section>
      </article>
    </li>
  )
}

export function EventSpeechesPage() {
  const { slug = '' } = useParams()
  const location = useLocation()
  const t = useTranslation()
  const { showToast } = useToast()
  const isOrganizerView = location.pathname.startsWith('/organizer/')
  const { data: event, isPending: eventPending, isError: eventError } =
    useEventDetail(slug)
  const speechesQuery = useEventSpeeches(event?.id)
  const staffQuery = useEventStaff(isOrganizerView ? event?.id : undefined)
  const saveSpeech = useUpdateAgendaSpeech(slug, event?.id)
  const assignSpeaker = useAssignEventSpeaker(slug, event?.id)
  const detachSpeaker = useDetachEventSpeaker(slug, event?.id)

  const speeches = useMemo(
    () =>
      [...(speechesQuery.data ?? [])].sort(
        (a, b) =>
          new Date(a.timeSlot.startAt).getTime() -
            new Date(b.timeSlot.startAt).getTime() ||
          a.order - b.order,
      ),
    [speechesQuery.data],
  )

  const handleSave = async (
    sessionId: string,
    speechText: string,
  ): Promise<boolean> => {
    try {
      await saveSpeech.mutateAsync({
        sessionId,
        speechText: speechText.trim() ? speechText : null,
      })
      showToast(t.eventSpeeches.savedNotice, 'success')
      return true
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : t.eventSpeeches.saveError,
        'error',
      )
      return false
    }
  }

  const handleAssign = async (
    sessionId: string,
    person: { name: string; email: string },
  ): Promise<boolean> => {
    try {
      await assignSpeaker.mutateAsync({ sessionId, ...person })
      showToast(t.eventSpeeches.assignedNotice, 'success')
      return true
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : t.eventSpeeches.assignError,
        'error',
      )
      return false
    }
  }

  const handleRemove = async (
    sessionId: string,
    speakerId: string,
  ): Promise<void> => {
    try {
      await detachSpeaker.mutateAsync({ sessionId, speakerId })
      showToast(t.eventSpeeches.removedNotice, 'success')
    } catch (error) {
      showToast(
        error instanceof ApiError
          ? error.message
          : t.eventSpeeches.removeError,
        'error',
      )
    }
  }

  if (eventPending) {
    return (
      <ScreenLayout
        headerVariant="back"
        title={t.eventSpeeches.title}
        tabRole={isOrganizerView ? 'organizer' : null}
        eventSlug={slug}
      >
        <p role="status" className="mt-4 rounded-[16px] bg-surface p-4 text-sm">
          {t.eventSpeeches.loading}
        </p>
      </ScreenLayout>
    )
  }

  if (eventError || !event) {
    return (
      <ScreenLayout
        headerVariant="back"
        title={t.eventSpeeches.title}
        tabRole={isOrganizerView ? 'organizer' : null}
        eventSlug={slug}
      >
        <p role="alert" className="mt-4 rounded-[14px] bg-surface p-4 text-sm">
          {t.eventSpeeches.error}
        </p>
      </ScreenLayout>
    )
  }

  if (speechesQuery.isPending) {
    return (
      <ScreenLayout
        headerVariant="back"
        title={t.eventSpeeches.title}
        tabRole={isOrganizerView ? 'organizer' : null}
        eventSlug={event.slug}
      >
        <p role="status" className="mt-4 rounded-[16px] bg-surface p-4 text-sm">
          {t.eventSpeeches.loading}
        </p>
      </ScreenLayout>
    )
  }

  if (speechesQuery.isError) {
    return (
      <ScreenLayout
        headerVariant="back"
        title={t.eventSpeeches.title}
        tabRole={isOrganizerView ? 'organizer' : null}
        eventSlug={event.slug}
      >
        <p role="alert" className="mt-4 rounded-[14px] bg-surface p-4 text-sm">
          {speechesQuery.error instanceof ApiError
            ? speechesQuery.error.message
            : t.eventSpeeches.error}
        </p>
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title={t.eventSpeeches.title}
      tabRole={isOrganizerView ? 'organizer' : null}
      eventSlug={event.slug}
    >
      <div className="space-y-4 pt-2">
        <header>
          <h2 className="text-[24px] font-bold text-foreground">
            {event.title}
          </h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            {t.eventSpeeches.description}
          </p>
        </header>

        {speeches.length === 0 ? (
          <p className="rounded-[16px] bg-surface p-4 text-sm text-muted-foreground">
            {t.eventSpeeches.empty}
          </p>
        ) : (
          <ul className="space-y-3">
            {speeches.map((item) => (
              <SpeechEntry
                key={item.id}
                item={item}
                timeZone={event.timezone}
                canEdit={isOrganizerView}
                isSaving={saveSpeech.isPending}
                staff={staffQuery.data ?? []}
                staffLoading={staffQuery.isPending}
                staffError={staffQuery.isError}
                isAssigning={assignSpeaker.isPending}
                isRemoving={detachSpeaker.isPending}
                onSave={handleSave}
                onAssign={handleAssign}
                onRemove={handleRemove}
              />
            ))}
          </ul>
        )}
      </div>
    </ScreenLayout>
  )
}
