import { ChevronLeft, FileText, Home, Moon, Sun, User } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useOptionalTheme } from '@/app/theme-context'
import { useTranslation } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'

function ThemeToggleButton() {
  const themeContext = useOptionalTheme()
  const labels = useTranslation().theme
  if (!themeContext) return null

  const { theme, toggleTheme } = themeContext
  const label = theme === 'dark' ? labels.switchToLight : labels.switchToDark
  const Icon = theme === 'dark' ? Sun : Moon

  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={toggleTheme}
      className="glass-control inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full text-foreground transition-all hover:bg-surface-strong/70 active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
    >
      <Icon className="h-[19px] w-[19px]" strokeWidth={1.9} />
    </button>
  )
}

export interface HeaderProps {
  variant: 'home' | 'back'
  title?: string
  onBack?: () => void
  className?: string
}

export function Header({ variant, title, onBack, className }: HeaderProps) {
  const navigate = useNavigate()

  const handleBack = () => {
    if (onBack) {
      onBack()
      return
    }
    if (window.history.length > 1) {
      navigate(-1)
    } else {
      navigate('/')
    }
  }

  if (variant === 'home') {
    return (
      <header
        className={cn(
          'glass-bar sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border/70 px-4',
          className,
        )}
      >
        <div className="flex items-center gap-2.5 md:hidden">
          <span
            aria-hidden="true"
            className="inline-flex h-8 w-8 items-center justify-center rounded-[9px] bg-primary text-[16px] font-bold text-white shadow-xs"
          >
            T
          </span>
          <span className="text-[18px] font-bold tracking-tight text-foreground">
            DT Events
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Open notes"
            onClick={() => navigate('/notes')}
            className="glass-control inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full text-foreground transition-all hover:bg-surface-strong/70 active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
          >
            <FileText className="h-[19px] w-[19px]" strokeWidth={1.9} />
          </button>
          <ThemeToggleButton />
          <button
            type="button"
            aria-label="Open profile"
            onClick={() => navigate('/profile')}
            className="glass-control inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full text-foreground transition-all hover:bg-surface-strong/70 active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
          >
            <User className="h-[19px] w-[19px]" strokeWidth={1.9} />
          </button>
        </div>
      </header>
    )
  }

  return (
    <header
      className={cn(
        'glass-bar sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border/70 pr-4 pl-3',
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          aria-label="Go back"
          onClick={handleBack}
          className="glass-control inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full text-foreground transition-all hover:bg-surface-strong/70 active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
        >
          <ChevronLeft className="h-5 w-5" strokeWidth={2.1} />
        </button>
        {title && (
          <h1 className="truncate text-[17px] font-semibold tracking-tight text-foreground">
            {title}
          </h1>
        )}
      </div>

      <div className="flex items-center gap-2">
        <ThemeToggleButton />
        <button
          type="button"
          aria-label="Go to Home"
          onClick={() => navigate('/')}
          className="glass-control inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full text-foreground transition-all hover:bg-surface-strong/70 active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
        >
          <Home className="h-[19px] w-[19px]" strokeWidth={1.9} />
        </button>
      </div>
    </header>
  )
}
