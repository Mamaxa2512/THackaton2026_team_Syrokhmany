export function getGoogleMapsSearchUrl(...locationParts: string[]): string | null {
  const query = locationParts
    .map((part) => part.trim())
    .filter(Boolean)
    .join(', ')
  if (!query) return null

  const params = new URLSearchParams({ api: '1', query })
  return `https://www.google.com/maps/search/?${params.toString()}`
}
