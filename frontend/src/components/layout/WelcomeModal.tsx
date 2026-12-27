import { ArrowRight } from 'lucide-react'
import { useEffect, useRef } from 'react'
import adaptionLogo from '../../assets/adaption-logo.svg'
import { RowhouseMark } from './Logo'
import { Button } from '../ui/Button'

interface WelcomeModalProps {
  open: boolean
  onEnter: () => void
}

export function WelcomeModal({ open, onEnter }: WelcomeModalProps) {
  const enterButtonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onEnter()
      }
    }
    window.addEventListener('keydown', handleKey)
    const previousFocus = document.activeElement as HTMLElement | null
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    enterButtonRef.current?.focus()
    return () => {
      window.removeEventListener('keydown', handleKey)
      document.body.style.overflow = previousOverflow
      previousFocus?.focus?.()
    }
  }, [open, onEnter])

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/25 backdrop-blur-sm p-4 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="welcome-modal-title"
      aria-describedby="welcome-modal-description"
    >
      <div className="w-full max-w-[460px] rounded-[10px] border border-border bg-surface p-7 sm:p-8 shadow-sm transition-opacity duration-150">
        <div className="flex flex-col items-center text-center">
          <RowhouseMark size={46} />
          <h2
            id="welcome-modal-title"
            className="mt-4 text-[24px] font-semibold tracking-[-0.025em] text-ink"
          >
            Rowhouse
          </h2>

          <p className="mt-2 text-[14px] font-medium text-accent">
            From raw data to clear decisions.
          </p>

          <p
            id="welcome-modal-description"
            className="mt-4 text-[13px] leading-[1.6] text-ink-secondary max-w-[360px]"
          >
            Upload CSV or Excel datasets to explore records, profile quality,
            and clean data with full version history. Build interactive charts,
            generate grounded dashboards, and ask natural-language questions
            backed by deterministic analytics.
          </p>

          <Button
            ref={enterButtonRef}
            variant="primary"
            size="lg"
            onClick={onEnter}
            className="mt-7 w-full sm:w-auto sm:min-w-[200px]"
          >
            Enter Workspace
            <ArrowRight className="h-4 w-4" />
          </Button>

          <div className="mt-7 pt-5 w-full border-t border-border flex items-center justify-center gap-2 text-[11px] text-ink-secondary">
            <span>Powered by</span>
            <img
              src={adaptionLogo}
              alt="Adaption"
              className="h-[17px] w-auto opacity-90"
            />
          </div>
        </div>
      </div>
    </div>
  )
}
