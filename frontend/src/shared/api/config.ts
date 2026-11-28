/**
 * Toggle between local mock API and the real FastAPI backend.
 * Set VITE_USE_MOCK=false in frontend/.env to hit the live backend.
 */
export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK !== 'false'

export async function mockDelay(ms = 120): Promise<void> {
  if (import.meta.env.MODE === 'test') return
  await new Promise((resolve) => setTimeout(resolve, ms))
}
