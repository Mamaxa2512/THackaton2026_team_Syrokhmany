import type { AgendaItem } from '@/entities/domain'
import { formatTimeInTimezone } from '@/shared/lib/date'

export interface NowCardProps {
  item: AgendaItem
  timeZone: string
}

export function NowCard({ item, timeZone }: NowCardProps) {
  const start = formatTimeInTimezone(item.timeSlot.startAt, timeZone)
  const end = formatTimeInTimezone(item.timeSlot.endAt, timeZone)
  const speaker = item.speakers?.[0]?.speaker

  return (
    <section className="rounded-[18px] bg-dark-card p-5 text-dark-card-foreground">
      <p className="text-[12px] font-semibold tracking-wider text-white/75 uppercase">
        NOW · {start}–{end}
      </p>
      <h2 className="mt-2.5 text-[24px] leading-tight font-bold tracking-tight text-white">
        {item.title}
      </h2>
      <p className="mt-3 text-[14px] text-white/75">
        {item.room ? `${item.room.name}` : 'Main Stage'}
        {speaker ? ` · Keynote with ${speaker.name}` : ''}
      </p>
    </section>
  )
}
