import { forwardRef, type ButtonHTMLAttributes } from 'react'
import { cn } from '../../utils/format'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md' | 'lg'
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'secondary', size = 'md', type = 'button', ...props }, ref) => {
    const variants: Record<NonNullable<ButtonProps['variant']>, string> = {
      primary:
        'bg-accent text-white border border-accent hover:bg-accent-hover disabled:opacity-50',
      secondary:
        'bg-surface text-ink border border-border hover:bg-muted disabled:opacity-50',
      ghost:
        'bg-transparent text-ink-secondary border border-transparent hover:bg-muted hover:text-ink disabled:opacity-50',
      danger:
        'bg-danger text-white border border-danger hover:opacity-90 disabled:opacity-50',
    }
    const sizes: Record<NonNullable<ButtonProps['size']>, string> = {
      sm: 'h-8 px-2.5 text-xs gap-1.5',
      md: 'h-9 px-3.5 text-[13px] gap-2',
      lg: 'h-10 px-4 text-sm gap-2',
    }

    return (
      <button
        ref={ref}
        type={type}
        className={cn(
          'inline-flex items-center justify-center rounded-[6px] font-medium transition-colors cursor-pointer disabled:cursor-not-allowed whitespace-nowrap',
          variants[variant],
          sizes[size],
          className,
        )}
        {...props}
      />
    )
  },
)
Button.displayName = 'Button'
