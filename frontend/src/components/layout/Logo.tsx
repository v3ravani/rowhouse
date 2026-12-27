import { cn } from '../../utils/format'

interface LogoProps {
  className?: string
  showWordmark?: boolean
  size?: number
  wordmarkClassName?: string
}

/** Rowhouse 3×2 grid brand mark matching the official logo. */
export function RowhouseMark({ size = 24, className }: { size?: number; className?: string }) {
  const height = Math.round(size * (20 / 30))
  return (
    <svg
      width={size}
      height={height}
      viewBox="0 0 30 20"
      fill="none"
      aria-hidden="true"
      className={cn('shrink-0', className)}
    >
      <rect x="0" y="0" width="8.4" height="8.4" rx="2.3" fill="#273B4B" />
      <rect x="10.8" y="0" width="8.4" height="8.4" rx="2.3" fill="#263B4B" />
      <rect x="21.6" y="0" width="8.4" height="8.4" rx="2.3" fill="#273A4B" />
      <rect x="0" y="11.2" width="8.4" height="8.4" rx="2.3" fill="#799AA8" />
      <rect x="10.8" y="11.2" width="8.4" height="8.4" rx="2.3" fill="#6F92A6" />
      <rect x="21.6" y="11.2" width="8.4" height="8.4" rx="2.3" fill="#9DB598" />
    </svg>
  )
}

export function Logo({ className, showWordmark = true, size = 26, wordmarkClassName }: LogoProps) {
  return (
    <span className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      <RowhouseMark size={size} />
      {showWordmark && (
        <span
          className={cn(
            'text-[15px] font-semibold tracking-[-0.02em] text-ink',
            wordmarkClassName,
          )}
        >
          Rowhouse
        </span>
      )}
    </span>
  )
}
