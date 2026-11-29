import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister'
import { QueryClient } from '@tanstack/react-query'
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client'
import type { ReactNode } from 'react'
import { USE_MOCK_API } from '@/shared/api/config'
import { ToastProvider } from '@/shared/ui/toast'
import { ThemeProvider } from './theme-provider'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      gcTime: 1000 * 60 * 60 * 24,
      networkMode: 'offlineFirst',
      retry: 1,
      refetchInterval: 5_000,
      refetchIntervalInBackground: false,
    },
  },
})

const localStoragePersister = createSyncStoragePersister({
  storage: typeof window !== 'undefined' ? window.localStorage : undefined,
  key: USE_MOCK_API ? 'dt-events-query-cache-mock-v2' : 'dt-events-query-cache-live-v2',
})

interface AppProvidersProps {
  children: ReactNode
}

export function AppProviders({ children }: AppProvidersProps) {
  return (
    <ThemeProvider>
      <PersistQueryClientProvider
        client={queryClient}
        persistOptions={{
          persister: localStoragePersister,
          maxAge: 1000 * 60 * 60 * 24,
          buster: 'live-api-v2',
          dehydrateOptions: {
            shouldDehydrateQuery: (query) =>
              query.state.status === 'success' && query.queryKey[0] !== 'auth',
          },
        }}
      >
        <ToastProvider>{children}</ToastProvider>
      </PersistQueryClientProvider>
    </ThemeProvider>
  )
}
