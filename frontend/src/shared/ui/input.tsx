import { useId, type InputHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
}

export function Input({ label, error, id, className, ...props }: InputProps) {
  const generatedId = useId()
  const inputId = id ?? props.name ?? generatedId

  return (
    <div className="space-y-1.5">
      {label && (
        <label
          htmlFor={inputId}
          className="block text-[13px] font-medium text-muted-foreground"
        >
          {label}
        </label>
      )}
      <input
        id={inputId}
        className={cn(
          'flex min-h-[48px] w-full rounded-[12px] border border-input-border bg-surface/90 px-4 py-3 text-[15px] text-foreground shadow-2xs placeholder:text-muted-foreground transition-all focus:border-primary focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:cursor-not-allowed disabled:bg-muted disabled:text-muted-foreground',
          error && 'border-destructive focus:border-destructive',
          className,
        )}
        {...props}
      />
      {error && (
        <p role="alert" className="text-[12px] font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

export interface TextareaProps
  extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
}

export function Textarea({
  label,
  error,
  id,
  className,
  rows = 3,
  ...props
}: TextareaProps) {
  const generatedId = useId()
  const textareaId = id ?? props.name ?? generatedId

  return (
    <div className="space-y-1.5">
      {label && (
        <label
          htmlFor={textareaId}
          className="block text-[13px] font-medium text-muted-foreground"
        >
          {label}
        </label>
      )}
      <textarea
        id={textareaId}
        rows={rows}
        className={cn(
          'flex min-h-[72px] w-full resize-y rounded-[12px] border border-input-border bg-surface/90 px-4 py-3 text-[15px] leading-snug text-foreground shadow-2xs placeholder:text-muted-foreground transition-all focus:border-primary focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20',
          error && 'border-destructive focus:border-destructive',
          className,
        )}
        {...props}
      />
      {error && (
        <p role="alert" className="text-[12px] font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
