import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'
import type { EventStatus, EventType } from '@/entities/domain'
import {
  useCreateEvent,
  useEventDetail,
  useUpdateEvent,
} from '@/features/events/use-events'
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
    title: z.string().trim().min(2, 'Enter an event name'),
    type: z.enum(['CONFERENCE', 'WORKSHOP', 'HACKATHON']),
    description: z.string().trim(),
    startAt: z.string().min(1, 'Pick a start date and time'),
    endAt: z.string().min(1, 'Pick an end date and time'),
    venueName: z.string().trim(),
    venueAddress: z.string().trim(),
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
  const createEventMutation = useCreateEvent()
  const updateEventMutation = useUpdateEvent(slug ?? '')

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
      status: existingEvent.status,
    })
  }, [existingEvent, form])

  const selectedType = useWatch({ control: form.control, name: 'type' })
  const selectedStatus = useWatch({ control: form.control, name: 'status' })
  const venueName = useWatch({ control: form.control, name: 'venueName' })
  const venueAddress = useWatch({ control: form.control, name: 'venueAddress' })

  const onSubmit = form.handleSubmit(async (values) => {
    const payload = {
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

        <div className="space-y-1.5">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Location
          </span>
          <PlaceCard
            name={venueName}
            address={venueAddress}
            onClick={() => setLocationSheetOpen(true)}
          />
        </div>

        <SegmentedControl<EventStatus>
          ariaLabel="Event visibility status"
          value={isCreateMode ? 'DRAFT' : selectedStatus}
          onChange={(next) => {
            if (!isCreateMode) {
              form.setValue('status', next, { shouldDirty: true })
            }
          }}
          options={[
            { value: 'DRAFT', label: 'Draft' },
            { value: 'PUBLISHED', label: 'Published' },
            { value: 'CANCELLED', label: 'Cancelled' },
          ]}
        />

        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={
            createEventMutation.isPending || updateEventMutation.isPending
          }
        >
          {createEventMutation.isPending || updateEventMutation.isPending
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
