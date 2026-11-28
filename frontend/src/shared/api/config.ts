/**
 * Toggle between local mock API and the real FastAPI backend.
 * The live backend is the default. Set VITE_USE_MOCK=true for the local prototype.
 */
export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK === 'true'

export async function mockDelay(ms = 120): Promise<void> {
  if (import.meta.env.MODE === 'test') return
  await new Promise((resolve) => setTimeout(resolve, ms))
}
