import { cva, type VariantProps } from 'class-variance-authority'
import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'

const buttonVariants = cva(
  'inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-[12px] px-5 text-[15px] font-semibold transition-all active:scale-[0.99] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-foreground hover:bg-[#c80066]',
        secondary:
          'border-[1.5px] border-primary bg-background text-primary hover:bg-primary-soft',
        outline:
          'border border-border bg-background text-foreground hover:bg-surface',
        ghost: 'bg-transparent text-primary hover:bg-primary-soft/60',
        danger: 'bg-destructive text-destructive-foreground hover:bg-[#b01818]',
      },
      size: {
        default: 'h-[52px]',
        sm: 'h-11 px-4 text-sm',
        lg: 'h-[54px] text-base',
      },
      fullWidth: {
        true: 'w-full',
        false: 'w-auto',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'default',
      fullWidth: false,
    },
  },
)

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export function Button({
  className,
  variant,
  size,
  fullWidth,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(buttonVariants({ variant, size, fullWidth }), className)}
      {...props}
    />
  )
}
