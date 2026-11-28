import type { AgendaItem, EventSummary } from '@/entities/domain'

function toIcsUtc(iso: string): string {
  const date = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getUTCFullYear()}${pad(date.getUTCMonth() + 1)}${pad(date.getUTCDate())}T${pad(date.getUTCHours())}${pad(date.getUTCMinutes())}${pad(date.getUTCSeconds())}Z`
}

function escapeIcs(value: string): string {
  return value
    .replace(/\\/g, '\\\\')
    .replace(/\n/g, '\\n')
    .replace(/,/g, '\\,')
    .replace(/;/g, '\\;')
}

export function buildIcsContent(
  event: EventSummary,
  items: AgendaItem[],
): string {
  const nowStamp = toIcsUtc(new Date().toISOString())
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//DT Events//Digital Event Experience//EN',
    'CALSCALE:GREGORIAN',
    `X-WR-CALNAME:${escapeIcs(event.title)}`,
  ]

  for (const item of items) {
    const location = item.room
      ? `${item.room.name}${event.venue ? `, ${event.venue.name}` : ''}`
      : (event.venue?.name ?? '')

    lines.push(
      'BEGIN:VEVENT',
      `UID:${item.id}@dt-events.local`,
      `DTSTAMP:${nowStamp}`,
      `DTSTART:${toIcsUtc(item.timeSlot.startAt)}`,
      `DTEND:${toIcsUtc(item.timeSlot.endAt)}`,
      `SUMMARY:${escapeIcs(item.title)}`,
      ...(item.description
        ? [`DESCRIPTION:${escapeIcs(item.description)}`]
        : []),
      ...(location ? [`LOCATION:${escapeIcs(location)}`] : []),
      'END:VEVENT',
    )
  }

  lines.push('END:VCALENDAR')
  return lines.join('\r\n')
}

export function triggerFileDownload(
  filename: string,
  content: string,
  mimeType: string,
): void {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

export function exportAgendaAsPrintablePdf(
  event: EventSummary,
  items: AgendaItem[],
): void {
  const rows = items
    .map((item) => {
      const start = new Intl.DateTimeFormat('en-GB', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        timeZone: event.timezone,
      }).format(new Date(item.timeSlot.startAt))
      const end = new Intl.DateTimeFormat('en-GB', {
        hour: '2-digit',
        minute: '2-digit',
        timeZone: event.timezone,
      }).format(new Date(item.timeSlot.endAt))
      const speakers =
        item.speakers?.map((s) => s.speaker.name).join(', ') ?? ''
      return `
        <tr>
          <td style="padding:10px;border-bottom:1px solid #e5e5e8;white-space:nowrap;color:#6b6b73;">${start}–${end}</td>
          <td style="padding:10px;border-bottom:1px solid #e5e5e8;">
            <strong style="display:block;color:#141416;">${item.title}</strong>
            ${item.room ? `<span style="color:#6b6b73;font-size:13px;">${item.room.name}</span>` : ''}
            ${speakers ? `<span style="color:#6b6b73;font-size:13px;"> · ${speakers}</span>` : ''}
          </td>
        </tr>
      `
    })
    .join('')

  const html = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>${event.title} — Agenda</title>
  </head>
  <body style="font-family:Inter,system-ui,sans-serif;max-width:720px;margin:32px auto;padding:0 16px;color:#141416;">
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px;">
      <span style="display:inline-flex;width:28px;height:28px;align-items:center;justify-content:center;border-radius:6px;background:#E20074;color:#fff;font-weight:700;">T</span>
      <strong>DT Events</strong>
    </div>
    <h1 style="margin:0 0 6px;">${event.title}</h1>
    <p style="margin:0 0 24px;color:#6b6b73;">${event.venue ? `${event.venue.name} · ${event.venue.address}` : 'Online'} (${event.timezone})</p>
    <table style="width:100%;border-collapse:collapse;">
      <tbody>${rows}</tbody>
    </table>
  </body>
</html>`

  const win = window.open('', '_blank', 'noopener,noreferrer')
  if (win) {
    win.document.write(html)
    win.document.close()
    win.focus()
    win.print()
  } else {
    triggerFileDownload(`${event.slug}-agenda.html`, html, 'text/html;charset=utf-8')
  }
}
