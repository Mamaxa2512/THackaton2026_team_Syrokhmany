import { describe, expect, it } from 'vitest'
import { getGoogleMapsSearchUrl } from '@/shared/lib/maps'

describe('Google Maps search links', () => {
  it('combines venue details into an encoded search URL', () => {
    expect(
      getGoogleMapsSearchUrl(' Telekom Campus ', 'Friedrich-Ebert-Allee 140'),
    ).toBe(
      'https://www.google.com/maps/search/?api=1&query=Telekom+Campus%2C+Friedrich-Ebert-Allee+140',
    )
  })

  it('returns no link when the location is blank', () => {
    expect(getGoogleMapsSearchUrl(' ', '')).toBeNull()
  })
})
