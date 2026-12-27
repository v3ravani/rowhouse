import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowRight,
  FileSpreadsheet,
  Pencil,
  Trash2,
  Upload,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { rowhouseApi } from '../api/rowhouse'
import { AppShell } from '../components/layout/AppShell'
import { Button } from '../components/ui/Button'
import { ConfirmDialog, Dialog } from '../components/ui/Dialog'
import { Input, Select } from '../components/ui/Field'
import { EmptyState, ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { Dataset, UploadPreview } from '../types/api'
import { cn, formatNumber, formatRelativeDate } from '../utils/format'

export function ProjectPage() {
  const { projectId = '' } = useParams<{ projectId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [dragging, setDragging] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [preview, setPreview] = useState<UploadPreview | null>(null)
  const [datasetName, setDatasetName] = useState('')
  const [renameTarget, setRenameTarget] = useState<Dataset | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<Dataset | null>(null)

  const aiStatusQuery = useQuery({
    queryKey: ['ai-status'],
    queryFn: () => rowhouseApi.aiStatus(),
    staleTime: 60_000,
  })

  const projectQuery = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => rowhouseApi.getProject(projectId),
    enabled: Boolean(projectId),
  })

  const datasetsQuery = useQuery({
    queryKey: ['datasets', projectId],
    queryFn: () => rowhouseApi.listDatasets(projectId),
    enabled: Boolean(projectId),
  })

  const previewMutation = useMutation({
    mutationFn: (file: File) => rowhouseApi.previewUpload(file),
    onSuccess: (data) => {
      setPreview(data)
      setUploadError(null)
      const base = (data.original_filename || 'Dataset').replace(/\.(csv|xlsx)$/i, '')
      setDatasetName(base)
    },
    onError: (err) => {
      setPreview(null)
      setUploadError(err instanceof Error ? err.message : 'Could not preview the selected file.')
    },
  })

  const sheetMutation = useMutation({
    mutationFn: (sheet: string) => rowhouseApi.previewExcelSheet(preview!.temp_file_id, sheet),
    onSuccess: (data) => {
      setPreview((prev) => ({
        ...data,
        original_filename: prev?.original_filename,
      }))
      setUploadError(null)
    },
    onError: (err) => setUploadError(err instanceof Error ? err.message : 'Failed to preview sheet.'),
  })

  const importMutation = useMutation({
    mutationFn: () =>
      rowhouseApi.importDataset({
        project_id: projectId,
        temp_file_id: preview!.temp_file_id,
        name: datasetName.trim(),
        selected_sheet: preview!.selected_sheet,
      }),
    onSuccess: (dataset) => {
      queryClient.invalidateQueries({ queryKey: ['datasets', projectId] })
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setPreview(null)
      setDatasetName('')
      navigate(`/datasets/${dataset.id}/overview`)
    },
    onError: (err) => setUploadError(err instanceof Error ? err.message : 'Failed to import dataset.'),
  })

  const renameMutation = useMutation({
    mutationFn: () => rowhouseApi.renameDataset(renameTarget!.id, renameValue.trim()),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['datasets', projectId] })
      setRenameTarget(null)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => rowhouseApi.deleteDataset(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['datasets', projectId] })
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setDeleteTarget(null)
    },
  })

  const handleFile = (file: File | undefined | null) => {
    if (!file) return
    if (!/\.(csv|xlsx)$/i.test(file.name)) {
      setUploadError('Unsupported file format. Please select a .csv or .xlsx file.')
      return
    }
    setUploadError(null)
    previewMutation.mutate(file)
  }

  const datasets = datasetsQuery.data || []

  return (
    <AppShell
      projectName={projectQuery.data?.name}
      aiConfigured={aiStatusQuery.data?.configured}
      topBarActions={
        <Button variant="primary" size="sm" onClick={() => fileInputRef.current?.click()}>
          <Upload className="h-3.5 w-3.5" />
          Upload dataset
        </Button>
      }
    >
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.xlsx"
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0])
          e.target.value = ''
        }}
      />

      {projectQuery.isLoading ? (
        <LoadingState label="Loading project..." />
      ) : projectQuery.isError ? (
        <ErrorState
          title="Project not found"
          message={projectQuery.error instanceof Error ? projectQuery.error.message : 'Failed to load project.'}
        />
      ) : (
        <div className="space-y-6">
          <div>
            <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">
              {projectQuery.data?.name}
            </h1>
            {projectQuery.data?.description && (
              <p className="mt-1 text-[13px] text-ink-secondary">{projectQuery.data.description}</p>
            )}
          </div>

          {/* Upload & Preview panel */}
          <Panel className="p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-ink">Import dataset</h2>
                <p className="text-xs text-ink-secondary">
                  Upload a CSV or Excel (.xlsx) file to preview columns and validate before importing.
                </p>
              </div>
              {preview && (
                <Button variant="ghost" size="sm" onClick={() => { setPreview(null); setUploadError(null) }}>
                  Cancel
                </Button>
              )}
            </div>

            {uploadError && <ErrorState title="Upload error" message={uploadError} />}

            {!preview ? (
              <div
                onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setDragging(false)
                  handleFile(e.dataTransfer.files?.[0])
                }}
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    fileInputRef.current?.click()
                  }
                }}
                className={cn(
                  'flex flex-col items-center justify-center rounded-[8px] border border-dashed px-6 py-10 text-center transition-colors cursor-pointer',
                  dragging
                    ? 'border-accent bg-accent/5'
                    : 'border-border-strong bg-muted/40 hover:bg-muted/70',
                )}
              >
                <Upload className="h-5 w-5 text-accent mb-2" />
                <p className="text-[13px] font-medium text-ink">
                  {previewMutation.isPending ? 'Reading and validating file...' : 'Drop a CSV or XLSX file here, or click to browse'}
                </p>
                <p className="mt-1 text-xs text-ink-secondary">
                  Original files are stored separately and never overwritten by cleaning operations.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="grid gap-3 md:grid-cols-2">
                  <div className="space-y-1.5">
                    <label htmlFor="dataset-name" className="text-xs font-medium text-ink">
                      Dataset name
                    </label>
                    <Input
                      id="dataset-name"
                      value={datasetName}
                      onChange={(e) => setDatasetName(e.target.value)}
                      placeholder="Dataset display name"
                    />
                  </div>
                  {preview.sheets.length > 0 && (
                    <div className="space-y-1.5">
                      <label htmlFor="excel-sheet" className="text-xs font-medium text-ink">
                        Excel sheet ({preview.sheets.length} available)
                      </label>
                      <Select
                        id="excel-sheet"
                        value={preview.selected_sheet || preview.sheets[0]}
                        onChange={(e) => sheetMutation.mutate(e.target.value)}
                        disabled={sheetMutation.isPending}
                      >
                        {preview.sheets.map((sheet) => (
                          <option key={sheet} value={sheet}>
                            {sheet}
                          </option>
                        ))}
                      </Select>
                    </div>
                  )}
                </div>

                {preview.empty_sheet ? (
                  <ErrorState
                    title="Empty sheet"
                    message={preview.error_message || 'Choose another sheet containing data rows.'}
                  />
                ) : (
                  <>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary tabular-nums">
                      <span><strong className="text-ink">{formatNumber(preview.row_count)}</strong> rows</span>
                      <span><strong className="text-ink">{preview.column_count}</strong> columns</span>
                      <span>Format: <strong className="text-ink uppercase">{preview.file_type}</strong></span>
                      {preview.selected_sheet && (
                        <span>Sheet: <strong className="text-ink">{preview.selected_sheet}</strong></span>
                      )}
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      {preview.columns_schema.map((col) => (
                        <span
                          key={col.name}
                          className="inline-flex items-center gap-1.5 rounded-[4px] border border-border bg-muted px-2 py-0.5 text-[11px]"
                        >
                          <span className="font-medium text-ink">{col.name}</span>
                          <span className="font-mono text-ink-secondary">{col.dtype}</span>
                        </span>
                      ))}
                    </div>

                    <div className="overflow-x-auto rounded-[6px] border border-border">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-muted border-b border-border">
                          <tr>
                            {preview.columns_schema.map((col) => (
                              <th key={col.name} className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                                {col.name}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border bg-surface">
                          {preview.preview_rows.slice(0, 8).map((row, idx) => (
                            <tr key={idx}>
                              {preview.columns_schema.map((col) => (
                                <td key={col.name} className="whitespace-nowrap px-3 py-1.5 text-ink-secondary tabular-nums">
                                  {row[col.name] === null || row[col.name] === undefined || row[col.name] === '' ? (
                                    <span className="italic text-ink-secondary/50">empty</span>
                                  ) : (
                                    String(row[col.name])
                                  )}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <div className="flex justify-end gap-2">
                      <Button variant="secondary" onClick={() => setPreview(null)}>
                        Cancel
                      </Button>
                      <Button
                        variant="primary"
                        disabled={!datasetName.trim() || importMutation.isPending}
                        onClick={() => importMutation.mutate()}
                      >
                        {importMutation.isPending ? 'Importing...' : 'Confirm import'}
                      </Button>
                    </div>
                  </>
                )}
              </div>
            )}
          </Panel>

          {/* Existing datasets */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Datasets</h2>
            {datasetsQuery.isLoading ? (
              <LoadingState label="Loading datasets..." />
            ) : datasets.length === 0 ? (
              <EmptyState
                icon={<FileSpreadsheet className="h-5 w-5" />}
                title="No datasets yet"
                description="Upload a CSV or Excel workbook above to generate an automatic dashboard, profile, and AI workspace."
              />
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {datasets.map((ds) => (
                  <Panel key={ds.id} className="p-4 flex flex-col justify-between">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <Link
                          to={`/datasets/${ds.id}/overview`}
                          className="truncate text-[14px] font-semibold text-ink hover:text-accent"
                        >
                          {ds.name}
                        </Link>
                        <div className="flex items-center gap-0.5 shrink-0">
                          <button
                            type="button"
                            aria-label={`Rename ${ds.name}`}
                            onClick={() => {
                              setRenameTarget(ds)
                              setRenameValue(ds.name)
                            }}
                            className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            aria-label={`Delete ${ds.name}`}
                            onClick={() => setDeleteTarget(ds)}
                            className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-danger-soft hover:text-danger"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                      <p className="mt-1 text-xs text-ink-secondary tabular-nums">
                        {formatNumber(ds.row_count)} rows · {ds.column_count} cols · {ds.file_type.toUpperCase()}
                        {ds.selected_sheet ? ` (${ds.selected_sheet})` : ''} · v{ds.active_version_number}
                        {ds.is_sample ? ' · Synthetic sample' : ''}
                      </p>
                    </div>
                    <div className="mt-4 pt-3 border-t border-border flex items-center justify-between text-xs text-ink-secondary">
                      <span>Updated {formatRelativeDate(ds.updated_at)}</span>
                      <Link
                        to={`/datasets/${ds.id}/overview`}
                        className="inline-flex items-center gap-1 font-medium text-accent hover:underline"
                      >
                        Open workspace
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  </Panel>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <Dialog open={Boolean(renameTarget)} onClose={() => setRenameTarget(null)} title="Rename dataset">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!renameValue.trim()) return
            renameMutation.mutate()
          }}
        >
          <Input value={renameValue} onChange={(e) => setRenameValue(e.target.value)} required autoFocus />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setRenameTarget(null)}>Cancel</Button>
            <Button variant="primary" type="submit" disabled={renameMutation.isPending}>Save</Button>
          </div>
        </form>
      </Dialog>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        title={`Delete "${deleteTarget?.name || ''}"?`}
        description="This permanently deletes the dataset, all version snapshots, saved charts, and conversation history."
        confirmLabel="Delete dataset"
        danger
        loading={deleteMutation.isPending}
      />
    </AppShell>
  )
}
