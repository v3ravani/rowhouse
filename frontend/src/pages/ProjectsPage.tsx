import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowRight,
  Database,
  Download,
  FolderKanban,
  Pencil,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { rowhouseApi } from '../api/rowhouse'
import { AppShell } from '../components/layout/AppShell'
import { WelcomeModal } from '../components/layout/WelcomeModal'
import { markWelcomeModalSeen, shouldShowWelcomeModal } from '../utils/welcome'
import { Button } from '../components/ui/Button'
import { ConfirmDialog, Dialog } from '../components/ui/Dialog'
import { Input, Select, Textarea } from '../components/ui/Field'
import { EmptyState, ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { Project } from '../types/api'
import { formatRelativeDate } from '../utils/format'

export function ProjectsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<'updated_at' | 'created_at' | 'name'>('updated_at')
  const [createOpen, setCreateOpen] = useState(false)
  const [newName, setNewName] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [editProject, setEditProject] = useState<Project | null>(null)
  const [editName, setEditName] = useState('')
  const [editDesc, setEditDesc] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [welcomeOpen, setWelcomeOpen] = useState<boolean>(() => shouldShowWelcomeModal())

  const handleEnterWorkspace = () => {
    markWelcomeModalSeen()
    setWelcomeOpen(false)
  }

  const aiStatusQuery = useQuery({
    queryKey: ['ai-status'],
    queryFn: () => rowhouseApi.aiStatus(),
    staleTime: 60_000,
  })

  const projectsQuery = useQuery({
    queryKey: ['projects', search, sort],
    queryFn: () =>
      rowhouseApi.listProjects({
        search: search.trim() || undefined,
        sort,
        order: sort === 'name' ? 'asc' : 'desc',
      }),
  })

  const createMutation = useMutation({
    mutationFn: () => rowhouseApi.createProject({ name: newName.trim(), description: newDesc.trim() }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setCreateOpen(false)
      setNewName('')
      setNewDesc('')
      setActionError(null)
      navigate(`/projects/${created.id}`)
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to create project.'),
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      rowhouseApi.updateProject(editProject!.id, { name: editName.trim(), description: editDesc.trim() }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setEditProject(null)
      setActionError(null)
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to update project.'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => rowhouseApi.deleteProject(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setDeleteTarget(null)
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to delete project.'),
  })

  const sampleMutation = useMutation({
    mutationFn: () => rowhouseApi.createSampleProject(),
    onSuccess: ({ dataset }) => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      navigate(`/datasets/${dataset.id}/overview`)
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : 'Failed to load sample dataset.'),
  })

  const projects = projectsQuery.data || []

  return (
    <AppShell
      aiConfigured={aiStatusQuery.data?.configured}
      topBarActions={
        <>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => sampleMutation.mutate()}
            disabled={sampleMutation.isPending}
          >
            <Database className="h-3.5 w-3.5" />
            {sampleMutation.isPending ? 'Loading sample...' : 'Try sample dataset'}
          </Button>
          <Button variant="primary" size="sm" onClick={() => { setActionError(null); setCreateOpen(true) }}>
            <Plus className="h-3.5 w-3.5" />
            New project
          </Button>
        </>
      }
    >
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Projects</h1>
            <p className="mt-1 text-[13px] text-ink-secondary">
              Organize datasets, profiles, saved charts, cleaning versions, and Adaption conversations.
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void rowhouseApi.downloadSample()}
            className="self-start sm:self-auto"
          >
            <Download className="h-3.5 w-3.5" />
            Download sample CSV
          </Button>
        </div>

        {actionError && <ErrorState message={actionError} />}

        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
          <div className="relative flex-1 max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-secondary" />
            <Input
              aria-label="Search projects"
              placeholder="Search projects..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <div className="w-full sm:w-48">
            <Select
              aria-label="Sort projects"
              value={sort}
              onChange={(e) => setSort(e.target.value as 'updated_at' | 'created_at' | 'name')}
            >
              <option value="updated_at">Sort: Last updated</option>
              <option value="created_at">Sort: Created date</option>
              <option value="name">Sort: Name (A–Z)</option>
            </Select>
          </div>
        </div>

        {projectsQuery.isLoading ? (
          <LoadingState label="Loading projects..." />
        ) : projectsQuery.isError ? (
          <ErrorState
            message={projectsQuery.error instanceof Error ? projectsQuery.error.message : 'Could not load projects.'}
            onRetry={() => void projectsQuery.refetch()}
          />
        ) : projects.length === 0 ? (
          <EmptyState
            icon={<FolderKanban className="h-5 w-5" />}
            title={search.trim() ? 'No matching projects' : 'Your data, in perspective.'}
            description={
              search.trim()
                ? 'Try a different search term or clear your search filter.'
                : 'Create a project to upload your own CSV or Excel dataset, or explore the bundled synthetic retail sales dataset in one click.'
            }
            action={
              <>
                <Button variant="primary" onClick={() => setCreateOpen(true)}>
                  <Plus className="h-4 w-4" />
                  Create project
                </Button>
                {!search.trim() && (
                  <Button
                    variant="secondary"
                    onClick={() => sampleMutation.mutate()}
                    disabled={sampleMutation.isPending}
                  >
                    <Database className="h-4 w-4" />
                    {sampleMutation.isPending ? 'Loading sample...' : 'Try sample dataset'}
                  </Button>
                )}
              </>
            }
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {projects.map((project) => (
              <Panel
                key={project.id}
                className="flex flex-col justify-between p-4 transition-colors hover:border-border-strong"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      to={`/projects/${project.id}`}
                      className="min-w-0 text-[15px] font-semibold text-ink hover:text-accent transition-colors truncate"
                    >
                      {project.name}
                    </Link>
                    <div className="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        aria-label={`Edit ${project.name}`}
                        onClick={() => {
                          setActionError(null)
                          setEditProject(project)
                          setEditName(project.name)
                          setEditDesc(project.description)
                        }}
                        className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete ${project.name}`}
                        onClick={() => {
                          setActionError(null)
                          setDeleteTarget(project)
                        }}
                        className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-danger-soft hover:text-danger"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  {project.description && (
                    <p className="mt-1.5 line-clamp-2 text-[13px] text-ink-secondary">
                      {project.description}
                    </p>
                  )}
                </div>

                <div className="mt-4 pt-3 border-t border-border flex items-center justify-between text-xs text-ink-secondary">
                  <span className="tabular-nums">
                    {project.dataset_count} {project.dataset_count === 1 ? 'dataset' : 'datasets'} · Updated{' '}
                    {formatRelativeDate(project.updated_at)}
                  </span>
                  <Link
                    to={`/projects/${project.id}`}
                    className="inline-flex items-center gap-1 font-medium text-accent hover:underline"
                  >
                    Open
                    <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>
              </Panel>
            ))}
          </div>
        )}
      </div>

      {/* Create dialog */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create project"
        description="Group related datasets, charts, and analyses together."
      >
        <form
          className="space-y-3.5"
          onSubmit={(e) => {
            e.preventDefault()
            if (!newName.trim()) return
            createMutation.mutate()
          }}
        >
          <div className="space-y-1.5">
            <label htmlFor="project-name" className="text-xs font-medium text-ink">
              Project name
            </label>
            <Input
              id="project-name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g., Q4 Regional Sales"
              required
              autoFocus
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="project-desc" className="text-xs font-medium text-ink">
              Description (optional)
            </label>
            <Textarea
              id="project-desc"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="What are you analyzing in this project?"
              rows={3}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={!newName.trim() || createMutation.isPending}>
              {createMutation.isPending ? 'Creating...' : 'Create project'}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Edit dialog */}
      <Dialog
        open={Boolean(editProject)}
        onClose={() => setEditProject(null)}
        title="Edit project"
      >
        <form
          className="space-y-3.5"
          onSubmit={(e) => {
            e.preventDefault()
            if (!editName.trim()) return
            updateMutation.mutate()
          }}
        >
          <div className="space-y-1.5">
            <label htmlFor="edit-project-name" className="text-xs font-medium text-ink">
              Project name
            </label>
            <Input
              id="edit-project-name"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="edit-project-desc" className="text-xs font-medium text-ink">
              Description
            </label>
            <Textarea
              id="edit-project-desc"
              value={editDesc}
              onChange={(e) => setEditDesc(e.target.value)}
              rows={3}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setEditProject(null)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={!editName.trim() || updateMutation.isPending}>
              {updateMutation.isPending ? 'Saving...' : 'Save changes'}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Delete confirmation */}
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        title={`Delete "${deleteTarget?.name || ''}"?`}
        description="This permanently deletes the project along with its uploaded datasets, versions, saved charts, and conversations."
        confirmLabel="Delete project"
        danger
        loading={deleteMutation.isPending}
      />

      <WelcomeModal open={welcomeOpen} onEnter={handleEnterWorkspace} />
    </AppShell>
  )
}
