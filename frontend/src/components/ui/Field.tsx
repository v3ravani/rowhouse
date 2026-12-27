import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { cn } from '../../utils/format'

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'h-9 w-full rounded-[6px] border border-border bg-surface px-3 text-[13px] text-ink placeholder:text-ink-secondary/70 focus:border-accent focus:outline-none disabled:bg-muted disabled:text-ink-secondary',
        className,
      )}
      {...props}
    />
  ),
)
Input.displayName = 'Input'

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        'h-9 w-full rounded-[6px] border border-border bg-surface px-2.5 text-[13px] text-ink focus:border-accent focus:outline-none disabled:bg-muted disabled:text-ink-secondary',
        className,
      )}
      {...props}
    />
  ),
)
Select.displayName = 'Select'

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        'w-full rounded-[6px] border border-border bg-surface px-3 py-2 text-[13px] text-ink placeholder:text-ink-secondary/70 focus:border-accent focus:outline-none disabled:bg-muted disabled:text-ink-secondary',
        className,
      )}
      {...props}
    />
  ),
)
Textarea.displayName = 'Textarea'
