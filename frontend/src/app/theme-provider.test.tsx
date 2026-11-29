import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { useTheme } from './theme-context'
import { ThemeProvider } from './theme-provider'

function ThemeProbe() {
  const { theme, toggleTheme } = useTheme()
  return <button onClick={toggleTheme}>{theme}</button>
}

describe('ThemeProvider', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  afterEach(() => {
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  it('uses the saved theme and updates the document when toggled', () => {
    window.localStorage.setItem('dt-events-theme', 'dark')

    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    )

    expect(screen.getByRole('button', { name: 'dark' })).toBeInTheDocument()
    expect(document.documentElement.dataset.theme).toBe('dark')

    fireEvent.click(screen.getByRole('button', { name: 'dark' }))

    expect(screen.getByRole('button', { name: 'light' })).toBeInTheDocument()
    expect(window.localStorage.getItem('dt-events-theme')).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })
})
