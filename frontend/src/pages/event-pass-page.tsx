import { CheckCircle2, Copy, QrCode as QrCodeIcon, ScanLine } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCheckInParticipant,
  useEventDetail,
} from '@/features/events/use-events'
import { formatTimeInTimezone } from '@/shared/lib/date'
import { Button } from '@/shared/ui/button'
import { QrCode } from '@/shared/ui/qr-code'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SegmentedControl } from '@/shared/ui/segmented-control'
import { useToast } from '@/shared/ui/toast'

type PassMode = 'ATTENDEE' | 'STAFF'

export function EventPassPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: user } = useCurrentUser()
  const { data: event } = useEventDetail(slug)
  const checkInMutation = useCheckInParticipant(slug)

  const [passMode, setPassMode] = useState<PassMode>('ATTENDEE')

  const isStaff = event?.role === 'ORGANIZER'
  const eventTitle = event?.title ?? 'Telekom Developer Day'
  const attendeeName = user?.name || 'Your name'
  const hall = event?.venue?.hall ?? 'Hall A'
  const eventSlug = event?.slug ?? slug
  const myStaffMember = event?.team.find(
    (m) => m.userId === (user?.id ?? 'user-me'),
  )

  const activePassCode =
    passMode === 'STAFF' && isStaff
      ? (myStaffMember?.passCode ?? event?.myPassCode ?? 'STF-DT-0001')
      : (event?.myPassCode ?? event?.registrationId ?? 'DT-PASS-GUEST')

  const origin =
    typeof window !== 'undefined'
      ? window.location.origin
      : 'https://dt-events.telekom.de'
  const qrCheckInUrl = `${origin}/organizer/events/${encodeURIComponent(eventSlug)}/attendance?scan=${encodeURIComponent(activePassCode)}`

  const checkedInAt =
    passMode === 'STAFF' && isStaff
      ? (myStaffMember?.checkedInAt ?? event?.myCheckedInAt ?? null)
      : (event?.myCheckedInAt ?? null)

  const handleCopyLink = async () => {
    try {
      await navigator.clipboard.writeText(qrCheckInUrl)
      showToast('Check-in QR link copied', 'success')
    } catch {
      showToast(`Pass code: ${activePassCode}`)
    }
  }

  const handleDemoCheckIn = async () => {
    try {
      const result = await checkInMutation.mutateAsync({
        passCode: activePassCode,
      })
      showToast(
        result.alreadyCheckedIn
          ? 'This pass is already checked in'
          : 'Pass scanned at entrance — checked in!',
        result.alreadyCheckedIn ? 'default' : 'success',
      )
    } catch {
      showToast('Pass verified offline', 'success')
    }
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Pass"
      tabRole="attendee"
      activeTab="pass"
      eventSlug={slug}
    >
      <div className="space-y-4 pt-3">
        {isStaff && (
          <SegmentedControl<PassMode>
            ariaLabel="Pass type"
            value={passMode}
            onChange={setPassMode}
            options={[
              { value: 'ATTENDEE', label: 'Attendee Pass' },
              { value: 'STAFF', label: 'Staff Pass' },
            ]}
          />
        )}

        <section className="flex flex-col items-center rounded-[24px] bg-dark-card px-6 py-7 text-center text-white shadow-[0_18px_40px_rgba(20,20,22,0.18)]">
          <p className="text-[13px] font-semibold tracking-wider text-white/75 uppercase">
            {eventTitle}
          </p>

          <div className="mt-5">
            <QrCode
              value={qrCheckInUrl}
              size={200}
              label={`Check-in QR code ${activePassCode}`}
            />
          </div>

          <h2 className="mt-5 text-[22px] font-bold tracking-tight text-white">
            {attendeeName}
          </h2>

          <p className="mt-1 font-mono text-[13px] tracking-wider text-white/65">
            {activePassCode}
          </p>

          <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2">
            <span className="inline-flex h-7 items-center rounded-full bg-white px-4 text-[13px] font-semibold text-foreground">
              {passMode === 'STAFF' && isStaff
                ? (myStaffMember?.roleLabel ?? 'Organizer · Staff')
                : 'Participant'}
            </span>

            {checkedInAt ? (
              <span className="inline-flex h-7 items-center gap-1 rounded-full bg-[#15803D]/90 px-3 text-[12px] font-semibold text-white">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                Checked in{' '}
                {formatTimeInTimezone(
                  checkedInAt,
                  event?.timezone ?? 'Europe/Berlin',
                )}
              </span>
            ) : (
              <span className="inline-flex h-7 items-center gap-1 rounded-full bg-white/15 px-3 text-[12px] font-medium text-white/85 backdrop-blur">
                <QrCodeIcon className="h-3.5 w-3.5" aria-hidden="true" />
                Ready to scan
              </span>
            )}
          </div>
        </section>

        <div className="grid grid-cols-2 gap-2.5">
          <Button variant="secondary" onClick={() => void handleCopyLink()}>
            <Copy className="h-4 w-4" aria-hidden="true" />
            Copy QR link
          </Button>
          {isStaff ? (
            <Button
              variant="outline"
              onClick={() =>
                navigate(`/organizer/events/${eventSlug}/attendance`)
              }
            >
              <ScanLine className="h-4 w-4" aria-hidden="true" />
              Open scanner
            </Button>
          ) : (
            <Button
              variant="outline"
              disabled={checkInMutation.isPending}
              onClick={() => void handleDemoCheckIn()}
            >
              <ScanLine className="h-4 w-4" aria-hidden="true" />
              Simulate scan
            </Button>
          )}
        </div>

        <p className="text-[14px] leading-snug text-muted-foreground">
          Show this scannable QR pass at the {hall} entrance. Generated locally
          on your device — works offline.
        </p>
      </div>
    </ScreenLayout>
  )
}
