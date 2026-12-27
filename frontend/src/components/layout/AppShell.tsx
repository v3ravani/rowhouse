import { useState, type ReactNode } from 'react'
import { NavLink, useLocation, useParams } from 'react-router-dom'
import {
  BarChart3,
  FolderKanban,
  LayoutDashboard,
  Lightbulb,
  Menu,
  MessageSquareText,
  ScanSearch,
  Sparkles,
  Table2,
  Wand2,
  X,
  Upload,
} from 'lucide-react'
import { cn } from '../../utils/format'
import { Logo } from './Logo'

interface AppShellProps {
  children: ReactNode
  projectName?: string
  datasetName?: string
  datasetVersion?: number
  aiConfigured?: boolean
  topBarActions?: ReactNode
}

export function AppShell({
  children,
  projectName,
  datasetName,
  datasetVersion,
  aiConfigured,
  topBarActions,
}: AppShellProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const { projectId, datasetId } = useParams<{ projectId?: string; datasetId?: string }>()
  const location = useLocation()

  const datasetNav = datasetId
    ? [
        { to: `/datasets/${datasetId}/overview`, label: 'Overview', icon: LayoutDashboard },
        { to: `/datasets/${datasetId}/explorer`, label: 'Data Explorer', icon: Table2 },
        { to: `/datasets/${datasetId}/profile`, label: 'Data Profile', icon: ScanSearch },
        { to: `/datasets/${datasetId}/charts`, label: 'Chart Builder', icon: BarChart3 },
        { to: `/datasets/${datasetId}/ask`, label: 'Ask Data', icon: MessageSquareText },
        { to: `/datasets/${datasetId}/insights`, label: 'Insights', icon: Lightbulb },
        { to: `/datasets/${datasetId}/cleaning`, label: 'Data Cleaning', icon: Wand2 },
      ]
    : []

  const closeMobile = () => setMobileMenuOpen(false)

  const sidebarContent = (
    <div className="flex h-full flex-col bg-surface border-r border-border">
      <div className="flex h-14 items-center justify-between px-4 border-b border-border">
        <NavLink to="/" onClick={closeMobile} className="focus:outline-none">
          <Logo />
        </NavLink>
        <button
          type="button"
          onClick={closeMobile}
          aria-label="Close navigation"
          className="rounded-[4px] p-1 text-ink-secondary hover:bg-muted lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav aria-label="Primary" className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        <div>
          <p className="px-2.5 mb-1.5 text-[11px] font-medium uppercase tracking-wider text-ink-secondary">
            Workspace
          </p>
          <ul className="space-y-0.5">
            <li>
              <NavLink
                to="/"
                end
                onClick={closeMobile}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-[13px] font-medium transition-colors',
                    isActive
                      ? 'bg-muted text-ink'
                      : 'text-ink-secondary hover:bg-muted/70 hover:text-ink',
                  )
                }
              >
                <FolderKanban className="h-4 w-4 shrink-0" />
                <span>Projects</span>
              </NavLink>
            </li>
            {projectId && (
              <li>
                <NavLink
                  to={`/projects/${projectId}`}
                  end
                  onClick={closeMobile}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-[13px] font-medium transition-colors',
                      isActive
                        ? 'bg-muted text-ink'
                        : 'text-ink-secondary hover:bg-muted/70 hover:text-ink',
                    )
                  }
                >
                  <Upload className="h-4 w-4 shrink-0" />
                  <span className="truncate">{projectName || 'Project datasets'}</span>
                </NavLink>
              </li>
            )}
          </ul>
        </div>

        {datasetId && (
          <div>
            <div className="px-2.5 mb-1.5 flex items-center justify-between">
              <p className="text-[11px] font-medium uppercase tracking-wider text-ink-secondary">
                Dataset
              </p>
              {datasetVersion !== undefined && (
                <span className="font-mono text-[10px] text-ink-secondary">v{datasetVersion}</span>
              )}
            </div>
            {datasetName && (
              <p className="px-2.5 mb-2 truncate text-[12px] font-medium text-ink" title={datasetName}>
                {datasetName}
              </p>
            )}
            <ul className="space-y-0.5">
              {datasetNav.map((item) => {
                const Icon = item.icon
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      onClick={closeMobile}
                      className={({ isActive }) =>
                        cn(
                          'flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-[13px] font-medium transition-colors',
                          isActive
                            ? 'bg-accent/10 text-accent'
                            : 'text-ink-secondary hover:bg-muted/70 hover:text-ink',
                        )
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </nav>

      <div className="border-t border-border px-4 py-3 text-[11px] text-ink-secondary">
        <div className="flex items-center justify-between">
          <span>Your data, in perspective.</span>
        </div>
        {aiConfigured !== undefined && (
          <div className="mt-1.5 flex items-center gap-1.5">
            <span
              className={cn(
                'h-1.5 w-1.5 rounded-full',
                aiConfigured ? 'bg-success' : 'bg-warning',
              )}
            />
            <span className="inline-flex items-center gap-1">
              <Sparkles className="h-3 w-3 opacity-70" />
              {aiConfigured ? 'Adaption connected' : 'Adaption not configured'}
            </span>
          </div>
        )}
      </div>
    </div>
  )

  return (
    <div className="min-h-screen w-full overflow-x-clip bg-canvas text-ink flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-ink/30"
            onClick={closeMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 max-w-[85vw] h-full">{sidebarContent}</aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 h-14 bg-surface/95 backdrop-blur-sm border-b border-border px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation"
              className="rounded-[6px] p-1.5 text-ink-secondary hover:bg-muted lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0 flex items-center gap-2 text-[13px]">
              {projectName ? (
                <>
                  <NavLink
                    to="/"
                    className="hidden sm:inline text-ink-secondary hover:text-ink transition-colors"
                  >
                    Projects
                  </NavLink>
                  <span className="hidden sm:inline text-ink-secondary/50">/</span>
                  {datasetName ? (
                    <>
                      <span className="truncate text-ink-secondary max-w-[140px] sm:max-w-[200px]">
                        {projectName}
                      </span>
                      <span className="text-ink-secondary/50">/</span>
                      <span className="truncate font-medium text-ink max-w-[160px] sm:max-w-[280px]">
                        {datasetName}
                      </span>
                    </>
                  ) : (
                    <span className="truncate font-medium text-ink">{projectName}</span>
                  )}
                </>
              ) : (
                <span className="font-medium text-ink">
                  {location.pathname === '/' ? 'Projects' : 'Rowhouse'}
                </span>
              )}
            </div>
          </div>
          {topBarActions && (
            <div className="flex items-center gap-2 shrink-0">{topBarActions}</div>
          )}
        </header>

        <main className="flex-1 min-w-0 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  )
}
