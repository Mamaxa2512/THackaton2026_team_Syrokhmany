import { Sparkles } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { QrScanner } from '@/shared/ui/qr-scanner'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

function resolveTargetFromQr(input: string): string {
  const trimmed = input.trim()
  if (!trimmed) return '/events/telekom-dev-day'

  // Support scanning an Attendee/Staff Check-in QR directly from Home scanner too
  try {
    const parsed = new URL(trimmed)
    const attendanceMatch = parsed.pathname.match(
      /\/organizer\/events\/([a-zA-Z0-9-_]+)\/attendance/,
    )
    const scanCode = parsed.searchParams.get('scan')
    if (attendanceMatch?.[1] && scanCode) {
      return `/organizer/events/${attendanceMatch[1]}/attendance?scan=${encodeURIComponent(scanCode)}`
    }
    const eventMatch = parsed.pathname.match(/\/events\/([a-zA-Z0-9-_]+)/)
    if (eventMatch?.[1]) {
      return `/events/${eventMatch[1]}`
    }
  } catch {
    // Plain slug or partial URL
  }

  const match = trimmed.match(/\/events\/([a-zA-Z0-9-_]+)/)
  if (match?.[1]) return `/events/${match[1]}`
  return `/events/${trimmed.replace(/^\/+|\/+$/g, '')}`
}

export function JoinEventPage() {
  const navigate = useNavigate()
  const { showToast } = useToast()
  const [linkValue, setLinkValue] = useState('')

  const handleDecodedQr = useCallback(
    (payload: string) => {
      const target = resolveTargetFromQr(payload)
      showToast('QR code recognized — opening...', 'success')
      navigate(target)
    },
    [navigate, showToast],
  )

  const handleSimulateScan = () => {
    showToast('QR code recognized: Telekom Developer Day', 'success')
    window.setTimeout(() => {
      navigate('/events/telekom-dev-day')
    }, 250)
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    navigate(resolveTargetFromQr(linkValue))
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Join event"
      tabRole="global"
      activeTab="home"
      bottomAction={
        <div className="space-y-2.5">
          <Button variant="primary" fullWidth onClick={handleSubmit}>
            Open event
          </Button>
          <p className="text-[13px] leading-snug text-muted-foreground">
            You land on the event overview, where you can register or open the
            schedule.
          </p>
        </div>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4 pt-2">
        <QrScanner
          active
          stopOnScan
          hint="Point camera at an event or check-in QR"
          onScan={handleDecodedQr}
        />

        <Button
          type="button"
          variant="outline"
          fullWidth
          onClick={handleSimulateScan}
        >
          <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
          Demo: open Telekom Developer Day
        </Button>

        <div className="space-y-1.5">
          <Input
            label="Or paste event link / slug"
            value={linkValue}
            onChange={(e) => setLinkValue(e.target.value)}
            placeholder="https://…/events/telekom-dev-day"
          />
        </div>
      </form>
    </ScreenLayout>
  )
}
