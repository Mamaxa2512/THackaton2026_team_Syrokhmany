import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { CalendarConnection } from '@/entities/domain'
import { ApiError } from '@/shared/api/client'
import {
  disconnectCalendarConnection,
  listCalendarConnections,
  startCalendarConnection,
  updateCalendarConnection,
} from '@/shared/api/calendar'
import { CalendarConnections } from './calendar-connections'

vi.mock('@/shared/api/calendar', () => ({
  listCalendarConnections: vi.fn(),
  startCalendarConnection: vi.fn(),
  updateCalendarConnection: vi.fn(),
  disconnectCalendarConnection: vi.fn(),
}))

const listMock = vi.mocked(listCalendarConnections)
const startMock = vi.mocked(startCalendarConnection)
const updateMock = vi.mocked(updateCalendarConnection)
const disconnectMock = vi.mocked(disconnectCalendarConnection)

function connection(
  overrides: Partial<CalendarConnection> = {},
): CalendarConnection {
  return {
    id: 'connection-1',
    provider: 'GOOGLE',
    account: 'attendee@example.com',
    status: 'ACTIVE',
    syncEnabled: true,
    lastSyncedAt: '2026-11-28T10:00:00Z',
    createdAt: '2026-11-01T10:00:00Z',
    missingEventCount: 0,
    ...overrides,
  }
}

function renderComponent() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <CalendarConnections />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  listMock.mockResolvedValue([])
  startMock.mockResolvedValue({ authorizationUrl: 'https://provider.example/auth' })
  updateMock.mockResolvedValue(connection())
  disconnectMock.mockResolvedValue(undefined)
})

describe('CalendarConnections', () => {
  it('shows the connected account and status', async () => {
    listMock.mockResolvedValue([connection()])

    renderComponent()

    expect(await screen.findByText('Google Calendar')).toBeInTheDocument()
    expect(screen.getByText(/attendee@example.com/)).toBeInTheDocument()
    expect(screen.getByText('Connected')).toBeInTheDocument()
  })

  it('offers both providers when nothing is connected', async () => {
    renderComponent()

    expect(
      await screen.findByRole('button', { name: 'Connect Google Calendar' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Connect Microsoft Calendar' }),
    ).toBeInTheDocument()
    expect(screen.getByText('No calendar is connected yet.')).toBeInTheDocument()
  })

  it('warns when both providers are connected', async () => {
    listMock.mockResolvedValue([
      connection(),
      connection({
        id: 'connection-2',
        provider: 'MICROSOFT',
        account: 'attendee@outlook.com',
      }),
    ])

    renderComponent()

    expect(
      await screen.findByText(/Both Google and Microsoft are connected/),
    ).toBeInTheDocument()
  })

  it('shows a reconnect banner for an expired connection', async () => {
    listMock.mockResolvedValue([connection({ status: 'REAUTH_REQUIRED' })])

    renderComponent()

    expect(
      await screen.findByText(/Access expired. Reconnect/),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reconnect' })).toBeInTheDocument()
  })

  it('surfaces events deleted in the external calendar', async () => {
    listMock.mockResolvedValue([connection({ missingEventCount: 1 })])

    renderComponent()

    expect(
      await screen.findByText(/Some events were deleted in your calendar/),
    ).toBeInTheDocument()
  })

  it('toggles sync for a connection', async () => {
    listMock.mockResolvedValue([connection()])

    renderComponent()

    const toggle = await screen.findByRole('switch')
    fireEvent.click(toggle)

    await waitFor(() => {
      expect(updateMock).toHaveBeenCalledWith('connection-1', false)
    })
  })

  it('asks for confirmation before disconnecting', async () => {
    listMock.mockResolvedValue([connection()])

    renderComponent()

    fireEvent.click(await screen.findByRole('button', { name: 'Disconnect' }))
    expect(
      screen.getByText(/Disconnect this calendar and stop syncing/),
    ).toBeInTheDocument()
    expect(disconnectMock).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('checkbox'))
    const buttons = screen.getAllByRole('button', { name: 'Disconnect' })
    fireEvent.click(buttons[buttons.length - 1])

    await waitFor(() => {
      expect(disconnectMock).toHaveBeenCalledWith('connection-1', true)
    })
  })

  it('shows a sign-in hint when the API returns 401', async () => {
    listMock.mockRejectedValue(new ApiError(401, 'unauthenticated', 'No session'))

    renderComponent()

    expect(
      await screen.findByText('Sign in to connect and manage calendars.'),
    ).toBeInTheDocument()
  })
})
