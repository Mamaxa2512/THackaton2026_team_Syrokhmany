import { zodResolver } from '@hookform/resolvers/zod'
import { ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import type { EventStatus, EventType } from '@/entities/domain'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCreateEvent,
  useEventDetail,
  useMyOrganizers,
  useUpdateEvent,
} from '@/features/events/use-events'
import { useCreateOrganizer } from '@/features/organizers/use-organizers'
import { USE_MOCK_API } from '@/shared/api/config'
import { getGoogleMapsSearchUrl } from '@/shared/lib/maps'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { Input, Textarea } from '@/shared/ui/input'
import { PlaceCard } from '@/shared/ui/place-card'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SegmentedControl } from '@/shared/ui/segmented-control'
import { useToast } from '@/shared/ui/toast'

const eventFormSchema = z
  .object({
    title: z.string().trim().min(1, 'Enter an event name'),
    type: z.enum(['CONFERENCE', 'WORKSHOP', 'HACKATHON']),
    description: z.string().trim().min(1, 'Enter an event description'),
    startAt: z.string().min(1, 'Pick a start date and time'),
    endAt: z.string().min(1, 'Pick an end date and time'),
    venueName: z.string().trim(),
    venueAddress: z.string().trim(),
    organizerId: z.string(),
    status: z.enum(['DRAFT', 'PUBLISHED', 'CANCELLED']),
  })
  .refine((data) => new Date(data.endAt) > new Date(data.startAt), {
    message: 'End time must be after start time',
    path: ['endAt'],
  })

type EventFormValues = z.infer<typeof eventFormSchema>

function toDatetimeLocalValue(iso: string): string {
  const date = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function getDefaultDates() {
  const now = Date.now()
  return {
    startAt: toDatetimeLocalValue(new Date(now + 86400000).toISOString()),
    endAt: toDatetimeLocalValue(new Date(now + 86400000 * 2).toISOString()),
  }
}

const TYPE_CHIPS: Array<{ value: 'CONFERENCE' | 'WORKSHOP' | 'HACKATHON'; label: string }> = [
  { value: 'CONFERENCE', label: 'Conference' },
  { value: 'WORKSHOP', label: 'Workshop' },
  { value: 'HACKATHON', label: 'Hackathon' },
]

export function EventDetailsPage() {
  const { slug } = useParams()
  const isCreateMode = !slug
  const navigate = useNavigate()
  const { showToast } = useToast()

  const { data: existingEvent } = useEventDetail(slug)
  const currentUserQuery = useCurrentUser()
  const createEventMutation = useCreateEvent()
  const createOrganizerMutation = useCreateOrganizer()
  const updateEventMutation = useUpdateEvent(slug ?? '')
  const showOrganizerSelector = isCreateMode && !USE_MOCK_API
  const organizersQuery = useMyOrganizers(showOrganizerSelector)
  const organizers = organizersQuery.data ?? []
  const defaultOrganizer = organizers[0]

  const [locationSheetOpen, setLocationSheetOpen] = useState(false)
  const [defaultDates] = useState(getDefaultDates)

  const form = useForm<EventFormValues>({
    resolver: zodResolver(eventFormSchema),
    defaultValues: {
      title: '',
      type: 'CONFERENCE',
      description: '',
      startAt: defaultDates.startAt,
      endAt: defaultDates.endAt,
      venueName: 'Telekom Campus, Bonn',
      venueAddress: 'Hall A · Friedrich-Ebert-Allee 140',
      organizerId: '',
      status: 'DRAFT',
    },
  })

  useEffect(() => {
    if (!existingEvent) return
    const allowedType: 'CONFERENCE' | 'WORKSHOP' | 'HACKATHON' =
      existingEvent.type === 'WORKSHOP' || existingEvent.type === 'HACKATHON'
        ? existingEvent.type
        : 'CONFERENCE'

    form.reset({
      title: existingEvent.title,
      type: allowedType,
      description: existingEvent.description,
      startAt: toDatetimeLocalValue(existingEvent.startAt),
      endAt: toDatetimeLocalValue(existingEvent.endAt),
      venueName: existingEvent.venue?.name ?? 'Telekom Campus, Bonn',
      venueAddress: existingEvent.venue?.address ?? '',
      organizerId: existingEvent.organizer?.id ?? '',
      status: existingEvent.status,
    })
  }, [existingEvent, form])

  useEffect(() => {
    if (
      showOrganizerSelector &&
      defaultOrganizer &&
      !form.getValues('organizerId')
    ) {
      form.setValue('organizerId', defaultOrganizer.id)
    }
  }, [defaultOrganizer, form, showOrganizerSelector])

  const selectedType = useWatch({ control: form.control, name: 'type' })
  const selectedStatus = useWatch({ control: form.control, name: 'status' })
  const venueName = useWatch({ control: form.control, name: 'venueName' })
  const venueAddress = useWatch({ control: form.control, name: 'venueAddress' })
  const mapsUrl = getGoogleMapsSearchUrl(venueName, venueAddress)
  const statusOptions: Array<{ value: EventStatus; label: string }> =
    isCreateMode
      ? [{ value: 'DRAFT', label: 'Draft' }]
      : existingEvent?.status === 'DRAFT'
        ? [
            { value: 'DRAFT', label: 'Draft' },
            { value: 'PUBLISHED', label: 'Published' },
          ]
        : existingEvent?.status === 'PUBLISHED'
          ? [
              { value: 'PUBLISHED', label: 'Published' },
              { value: 'CANCELLED', label: 'Cancelled' },
            ]
          : [{ value: 'CANCELLED', label: 'Cancelled' }]

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      let organizerId = values.organizerId || organizers[0]?.id
      if (isCreateMode && showOrganizerSelector && !organizerId) {
        const user = currentUserQuery.data
        if (!user) {
          throw new Error('Sign in before creating an event.')
        }
        const ownerName = user.name?.trim() || user.email.split('@')[0]
        const organizer = await createOrganizerMutation.mutateAsync({
          name: `${ownerName}'s event team`,
          slug: `personal-events-${user.id.replaceAll('-', '').toLowerCase()}`,
        })
        organizerId = organizer.id
      }

      const payload = {
        organizerId: showOrganizerSelector ? organizerId : undefined,
        title: values.title,
        type: values.type as EventType,
        description: values.description,
        startAt: new Date(values.startAt).toISOString(),
        endAt: new Date(values.endAt).toISOString(),
        venueName: values.venueName,
        venueAddress: values.venueAddress,
        status: isCreateMode ? ('DRAFT' as EventStatus) : values.status,
      }

      if (isCreateMode) {
        const created = await createEventMutation.mutateAsync(payload)
        showToast('Event saved as draft', 'success')
        navigate(`/organizer/events/${created.slug}`, { replace: true })
        return
      }

      await updateEventMutation.mutateAsync(payload)
      showToast('Event details saved', 'success')
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not save the event.',
        'error',
      )
    }
  })

  return (
    <ScreenLayout
      headerVariant="back"
      title="Event details"
      tabRole={isCreateMode ? 'global' : 'organizer'}
      activeTab={isCreateMode ? 'home' : 'edit'}
      eventSlug={slug}
    >
      <form onSubmit={onSubmit} className="space-y-4 pt-2 pb-4" noValidate>
        <Input
          label="Event name"
          placeholder="Telekom Developer Day"
          error={form.formState.errors.title?.message}
          {...form.register('title')}
        />

        <div className="space-y-2">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Type
          </span>
          <div className="flex flex-wrap gap-2">
            {TYPE_CHIPS.map((chip) => (
              <Chip
                key={chip.value}
                active={selectedType === chip.value}
                onClick={() =>
                  form.setValue('type', chip.value, { shouldDirty: true })
                }
              >
                {chip.label}
              </Chip>
            ))}
          </div>
        </div>

        <Textarea
          label="Description"
          rows={3}
          placeholder="Two days of talks, hands-on labs and networking with Deutsche Telekom engineers and partners."
          error={form.formState.errors.description?.message}
          {...form.register('description')}
        />

        <div className="grid grid-cols-2 gap-3">
          <Input
            label="Starts"
            type="datetime-local"
            error={form.formState.errors.startAt?.message}
            {...form.register('startAt')}
          />
          <Input
            label="Ends"
            type="datetime-local"
            error={form.formState.errors.endAt?.message}
            {...form.register('endAt')}
          />
        </div>

        {showOrganizerSelector && (
          <div className="space-y-2">
            <label
              htmlFor="organizer-team"
              className="block text-[13px] font-medium text-muted-foreground"
            >
              Organizer team
            </label>
            {organizersQuery.isPending ? (
              <p className="text-sm text-muted-foreground">
                Loading organizer teams...
              </p>
            ) : organizersQuery.isError ? (
              <p role="alert" className="text-sm text-destructive">
                Could not load your organizer teams. Saving will try to create
                a new team for you.
              </p>
            ) : organizers.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                We’ll create your organizer team when you save. You’ll be its
                owner and can invite teammates afterward.
              </p>
            ) : organizers.length === 1 ? (
              <>
                <input type="hidden" {...form.register('organizerId')} />
                <p className="rounded-lg bg-surface px-3 py-2 text-sm text-foreground">
                  {organizers[0].name}
                </p>
              </>
            ) : (
              <select
                id="organizer-team"
                {...form.register('organizerId')}
                className="min-h-11 w-full rounded-lg border border-border bg-background px-3 text-sm text-foreground"
              >
                <option value="">Choose an organizer team</option>
                {organizers.map((organizer) => (
                  <option key={organizer.id} value={organizer.id}>
                    {organizer.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        )}

        <div className="space-y-1.5">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Location
          </span>
          <PlaceCard
            name={venueName}
            address={venueAddress}
            onClick={() => setLocationSheetOpen(true)}
          />
          {mapsUrl && (
            <a
              href={mapsUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-2 text-[14px] font-semibold text-primary hover:underline"
            >
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              Open in Google Maps
            </a>
          )}
        </div>

        <SegmentedControl<EventStatus>
          ariaLabel="Event visibility status"
          value={isCreateMode ? 'DRAFT' : selectedStatus}
          onChange={(next) => {
            if (!isCreateMode) {
              form.setValue('status', next, { shouldDirty: true })
            }
          }}
          options={statusOptions}
        />

        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={
            createEventMutation.isPending ||
            createOrganizerMutation.isPending ||
            updateEventMutation.isPending ||
            (showOrganizerSelector &&
              (organizersQuery.isPending || currentUserQuery.isPending))
          }
        >
          {createEventMutation.isPending ||
          createOrganizerMutation.isPending ||
          updateEventMutation.isPending
            ? 'Saving...'
            : 'Save event'}
        </Button>

        <p className="text-[13px] text-muted-foreground">
          New events are saved as drafts until you publish them.
        </p>
      </form>

      <BottomSheet
        open={locationSheetOpen}
        title="Event location"
        onClose={() => setLocationSheetOpen(false)}
      >
        <div className="space-y-4">
          <Input
            label="Venue name"
            placeholder="Telekom Campus, Bonn"
            value={venueName}
            onChange={(e) =>
              form.setValue('venueName', e.target.value, { shouldDirty: true })
            }
          />
          <Input
            label="Street address & hall"
            placeholder="Hall A · Friedrich-Ebert-Allee 140"
            value={venueAddress}
            onChange={(e) =>
              form.setValue('venueAddress', e.target.value, {
                shouldDirty: true,
              })
            }
          />
          <Button
            variant="primary"
            fullWidth
            onClick={() => setLocationSheetOpen(false)}
          >
            Confirm location
          </Button>
        </div>
      </BottomSheet>
    </ScreenLayout>
  )
}
