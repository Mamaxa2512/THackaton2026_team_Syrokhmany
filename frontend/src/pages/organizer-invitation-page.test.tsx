import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { OrganizerInvitationPage } from '@/pages/organizer-invitation-page'
import { ToastProvider } from '@/shared/ui/toast'

const mocks = vi.hoisted(() => ({
  acceptInvitation: vi.fn(),
}))

vi.mock('@/features/auth/use-auth', () => ({
  useCurrentUser: () => ({
    data: { id: 'user-id', email: 'member@example.com', name: 'Member' },
    isPending: false,
    isError: false,
  }),
}))

vi.mock('@/features/organizers/use-organizers', () => ({
  useAcceptOrganizerInvitation: () => ({
    mutateAsync: mocks.acceptInvitation,
    isPending: false,
  }),
}))

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter
          initialEntries={['/invitations/invitation-id#token=secret-token']}
        >
          <Routes>
            <Route
              path="/invitations/:invitationId"
              element={<OrganizerInvitationPage />}
            />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  )
}

describe('organizer invitation page', () => {
  beforeEach(() => {
    mocks.acceptInvitation.mockReset().mockResolvedValue({})
  })

  it('accepts the one-time link token for the signed-in user', async () => {
    renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Join team' }))

    await waitFor(() => {
      expect(mocks.acceptInvitation).toHaveBeenCalledWith({
        invitationId: 'invitation-id',
        token: 'secret-token',
      })
    })
  })
})
