import { QrCode } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

function extractSlugFromLink(input: string): string {
  const trimmed = input.trim()
  if (!trimmed) return 'telekom-dev-day'
  const match = trimmed.match(/\/events\/([a-zA-Z0-9-_]+)/)
  if (match?.[1]) return match[1]
  return trimmed.replace(/^\/+|\/+$/g, '')
}

export function JoinEventPage() {
  const navigate = useNavigate()
  const { showToast } = useToast()
  const [linkValue, setLinkValue] = useState('')
  const [scanning, setScanning] = useState(false)

  const handleSimulateScan = () => {
    setScanning(true)
    showToast('QR code recognized: Telekom Developer Day', 'success')
    window.setTimeout(() => {
      navigate('/events/telekom-dev-day')
    }, 350)
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    const slug = extractSlugFromLink(linkValue)
    navigate(`/events/${slug}`)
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
        <button
          type="button"
          onClick={handleSimulateScan}
          aria-label="Scan event QR code"
          className="group relative flex h-[250px] w-full cursor-pointer flex-col items-center justify-center overflow-hidden rounded-[22px] bg-dark-card text-white transition-transform active:scale-[0.99] focus-visible:outline-2 focus-visible:outline-ring"
        >
          <QrCode
            className="h-24 w-24 text-white transition-transform group-hover:scale-105"
            strokeWidth={1.7}
            aria-hidden="true"
          />
          <span className="mt-4 rounded-full bg-white/10 px-3 py-1 text-[12px] font-medium text-white/85">
            {scanning ? 'Scanning QR...' : 'Tap viewfinder to simulate QR scan'}
          </span>
        </button>

        <div className="space-y-1.5">
          <p className="text-[14px] text-muted-foreground">
            Point your camera at the event QR code
          </p>
          <Input
            label="or paste the event link"
            value={linkValue}
            onChange={(e) => setLinkValue(e.target.value)}
            placeholder="https://…/events/telekom-dev-day"
          />
        </div>
      </form>
    </ScreenLayout>
  )
}
