import { useQuery } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { AppProviders } from './providers'

interface PollingProbeProps {
  queryId: number
  queryFn: () => Promise<string>
}

function PollingProbe({ queryId, queryFn }: PollingProbeProps) {
  const { data } = useQuery({
    queryKey: ['polling-test', queryId],
    queryFn,
  })

  return <p>{data ?? 'Loading'}</p>
}

describe('AppProviders', () => {
  it(
    'refreshes active server queries without a page reload',
    async () => {
      const queryId = Date.now()
      const queryFn = vi
        .fn()
        .mockResolvedValueOnce('Initial data')
        .mockResolvedValue('Updated data')

      render(
        <AppProviders>
          <PollingProbe queryId={queryId} queryFn={queryFn} />
        </AppProviders>,
      )

      expect(await screen.findByText('Initial data')).toBeInTheDocument()
      await waitFor(() => expect(queryFn).toHaveBeenCalledTimes(2), {
        timeout: 6_500,
      })
      expect(screen.getByText('Updated data')).toBeInTheDocument()
    },
    8_000,
  )
})
