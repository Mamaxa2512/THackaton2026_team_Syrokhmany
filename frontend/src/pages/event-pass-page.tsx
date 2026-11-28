import { useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import { useEventDetail } from '@/features/events/use-events'
import { QrCode } from '@/shared/ui/qr-code'
import { ScreenLayout } from '@/shared/ui/screen-layout'

export function EventPassPage() {
  const { slug = '' } = useParams()
  const { data: user } = useCurrentUser()
  const { data: event } = useEventDetail(slug)

  const eventTitle = event?.title ?? 'Telekom Developer Day'
  const attendeeName = user?.name || 'Your name'
  const hall = event?.venue?.hall ?? 'Hall A'
  const qrPayload = `${event?.slug ?? slug}:${event?.registrationId ?? user?.email ?? 'GUEST'}`

  return (
    <ScreenLayout
      headerVariant="back"
      title="Pass"
      tabRole="attendee"
      activeTab="pass"
      eventSlug={slug}
    >
      <div className="space-y-4 pt-3">
        <section className="flex flex-col items-center rounded-[24px] bg-dark-card px-6 py-7 text-center text-white">
          <p className="text-[13px] font-semibold tracking-wider text-white/75 uppercase">
            {eventTitle}
          </p>

          <div className="mt-5 flex h-[220px] w-[220px] items-center justify-center rounded-[20px] bg-white p-4">
            <QrCode value={qrPayload} size={188} />
          </div>

          <h2 className="mt-5 text-[22px] font-bold tracking-tight text-white">
            {attendeeName}
          </h2>

          <span className="mt-3 inline-flex h-7 items-center rounded-full bg-white px-4 text-[13px] font-medium text-muted-foreground">
            Participant
          </span>
        </section>

        <p className="text-[14px] leading-snug text-muted-foreground">
          Show this at the {hall} entrance. It works offline.
        </p>
      </div>
    </ScreenLayout>
  )
}
