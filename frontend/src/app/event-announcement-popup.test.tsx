import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type {
  EventUpdateChannelPrefs,
  EventUpdateMessage,
} from '@/entities/domain'
import { EventAnnouncementPopup } from './event-announcement-popup'

const mocks = vi.hoisted(() => ({
  useEventUpdates: vi.fn(),
}))

vi.mock('@/features/events/use-events', () => ({
  useEventUpdates: mocks.useEventUpdates,
}))

const preferences: EventUpdateChannelPrefs = {
  scheduleChanges: true,
  reminders: true,
  announcements: true,
  partnersOffers: true,
}

function announcement(id: string, body: string): EventUpdateMessage {
  return {
    id,
    eventId: 'event-1',
    channel: 'announcements',
    title: 'Announcement',
    body,
    sentAt: '2026-01-01T10:00:00Z',
  }
}

function CurrentPath() {
  const location = useLocation()
  return <p data-testid="current-path">{location.pathname}</p>
}

function renderPopup() {
  return render(
    <MemoryRouter initialEntries={['/events/summit/schedule']}>
      <EventAnnouncementPopup />
      <CurrentPath />
    </MemoryRouter>,
  )
}

describe('EventAnnouncementPopup', () => {
  beforeEach(() => {
    mocks.useEventUpdates.mockReset()
  })

  it('shows a popup for a new announcement and opens the event updates', () => {
    const existingAnnouncement = announcement('existing', 'Old news')
    mocks.useEventUpdates.mockReturnValue({
      data: {
        preferences,
        messages: [existingAnnouncement],
      },
    })

    const view = renderPopup()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()

    const newAnnouncement = announcement('new', 'The venue has changed')
    mocks.useEventUpdates.mockReturnValue({
      data: {
        preferences,
        messages: [newAnnouncement, existingAnnouncement],
      },
    })
    view.rerender(
      <MemoryRouter initialEntries={['/events/summit/schedule']}>
        <EventAnnouncementPopup />
        <CurrentPath />
      </MemoryRouter>,
    )

    expect(screen.getByRole('status')).toHaveTextContent(
      'The venue has changed',
    )
    fireEvent.click(screen.getByRole('button', { name: 'View updates' }))
    expect(screen.getByTestId('current-path')).toHaveTextContent(
      '/events/summit/updates',
    )
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('does not pop up announcements when the channel is muted', () => {
    mocks.useEventUpdates.mockReturnValue({
      data: {
        preferences: { ...preferences, announcements: false },
        messages: [],
      },
    })

    const view = renderPopup()
    mocks.useEventUpdates.mockReturnValue({
      data: {
        preferences: { ...preferences, announcements: false },
        messages: [announcement('new', 'Muted announcement')],
      },
    })
    view.rerender(
      <MemoryRouter initialEntries={['/events/summit/schedule']}>
        <EventAnnouncementPopup />
        <CurrentPath />
      </MemoryRouter>,
    )

    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})
