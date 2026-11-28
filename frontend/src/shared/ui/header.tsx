import { ChevronLeft, FileText, Home, User } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { cn } from '@/shared/lib/cn'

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
          'sticky top-0 z-30 flex h-14 items-center justify-between bg-background/95 px-4 backdrop-blur',
          className,
        )}
      >
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="inline-flex h-8 w-8 items-center justify-center rounded-[8px] bg-primary text-[16px] font-bold text-white"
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
            className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full bg-surface text-foreground transition-colors hover:bg-surface-strong focus-visible:outline-2 focus-visible:outline-ring"
          >
            <FileText className="h-[19px] w-[19px]" strokeWidth={1.9} />
          </button>
          <button
            type="button"
            aria-label="Open profile"
            onClick={() => navigate('/profile')}
            className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full bg-surface text-foreground transition-colors hover:bg-surface-strong focus-visible:outline-2 focus-visible:outline-ring"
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
        'sticky top-0 z-30 flex h-14 items-center justify-between bg-background/95 pr-4 pl-3 backdrop-blur',
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          aria-label="Go back"
          onClick={handleBack}
          className="inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full bg-surface text-foreground transition-colors hover:bg-surface-strong focus-visible:outline-2 focus-visible:outline-ring"
        >
          <ChevronLeft className="h-5 w-5" strokeWidth={2.1} />
        </button>
        {title && (
          <h1 className="truncate text-[17px] font-semibold tracking-tight text-foreground">
            {title}
          </h1>
        )}
      </div>

      <button
        type="button"
        aria-label="Go to Home"
        onClick={() => navigate('/')}
        className="inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full bg-surface text-foreground transition-colors hover:bg-surface-strong focus-visible:outline-2 focus-visible:outline-ring"
      >
        <Home className="h-[19px] w-[19px]" strokeWidth={1.9} />
      </button>
    </header>
  )
}
