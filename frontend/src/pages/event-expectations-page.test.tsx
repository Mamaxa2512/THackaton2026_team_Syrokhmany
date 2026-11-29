import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { EventExpectationsPage } from '@/pages/event-expectations-page'
import { ToastProvider } from '@/shared/ui/toast'

const mocks = vi.hoisted(() => ({
  expectation: null as { expectation: string } | null,
  saveExpectation: vi.fn(),
}))

vi.mock('@/features/auth/use-auth', () => ({
  useCurrentUser: () => ({
    data: { id: 'attendee-1', email: 'attendee@example.com' },
    isPending: false,
  }),
}))

vi.mock('@/features/events/use-events', () => ({
  useEventDetail: () => ({
    data: { slug: 'summit', title: 'Tech Summit' },
    isPending: false,
    isError: false,
  }),
}))

vi.mock('@/features/events/use-participation', () => ({
  useMyEventExpectation: () => ({
    data: mocks.expectation,
    isPending: false,
    isError: false,
  }),
  useSetMyEventExpectation: () => ({
    mutateAsync: mocks.saveExpectation,
    isPending: false,
  }),
}))

function renderPage() {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={['/events/summit/expectations']}>
        <Routes>
          <Route
            path="/events/:slug/expectations"
            element={<EventExpectationsPage />}
          />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  )
}

describe('event expectations page', () => {
  beforeEach(() => {
    mocks.expectation = { expectation: 'Initial expectation' }
    mocks.saveExpectation.mockReset().mockImplementation(async (expectation: string) => {
      mocks.expectation = { expectation }
      return mocks.expectation
    })
  })

  it('shows refreshed data after a saved draft is updated elsewhere', async () => {
    const view = renderPage()
    const input = screen.getByRole('textbox', {
      name: 'What do you hope to get from this event?',
    })

    fireEvent.change(input, { target: { value: 'Saved expectation' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save my expectations' }))

    await waitFor(() => {
      expect(mocks.saveExpectation).toHaveBeenCalledWith('Saved expectation')
    })
    expect(input).toHaveValue('Saved expectation')

    mocks.expectation = { expectation: 'Updated in another tab' }
    view.rerender(
      <ToastProvider>
        <MemoryRouter initialEntries={['/events/summit/expectations']}>
          <Routes>
            <Route
              path="/events/:slug/expectations"
              element={<EventExpectationsPage />}
            />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    )

    expect(
      screen.getByRole('textbox', {
        name: 'What do you hope to get from this event?',
      }),
    ).toHaveValue('Updated in another tab')
  })
})
