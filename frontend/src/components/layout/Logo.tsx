import { cn } from '../../utils/format'

interface LogoProps {
  className?: string
  showWordmark?: boolean
  size?: number
}

/** Minimal geometric row-based brand mark for Rowhouse. */
export function Logo({ className, showWordmark = true, size = 24 }: LogoProps) {
  return (
    <span className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 32 32"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="32" height="32" rx="7" fill="#202321" />
        <rect x="6" y="7" width="20" height="4" rx="1.2" fill="#F8F7F1" />
        <rect x="6" y="14" width="13" height="4" rx="1.2" fill="#8BA5B0" />
        <rect x="21" y="14" width="5" height="4" rx="1.2" fill="#A3AA91" />
        <rect x="6" y="21" width="17" height="4" rx="1.2" fill="#405D70" />
      </svg>
      {showWordmark && (
        <span className="text-[15px] font-semibold tracking-[-0.02em] text-ink">
          Rowhouse
        </span>
      )}
    </span>
  )
}
