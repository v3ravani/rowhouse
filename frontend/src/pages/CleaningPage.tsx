import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Eye, History, RotateCcw, Undo2, Wand2 } from 'lucide-react'
import { useState } from 'react'
import { rowhouseApi } from '../api/rowhouse'
import { FilterBuilder } from '../components/data/FilterBuilder'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/Dialog'
import { Input, Select } from '../components/ui/Field'
import { ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { CleaningPreview, ColumnSchema, FilterCondition } from '../types/api'
import { cn, formatNumber, formatRelativeDate } from '../utils/format'
import { DatasetLayout } from './DatasetLayout'

const OPERATIONS = [
  { id: 'remove_duplicates', label: 'Remove duplicate rows', destructive: true, needsCols: false },
  { id: 'drop_missing_rows', label: 'Remove rows with missing values', destructive: true, needsCols: false },
  { id: 'drop_high_missing_columns', label: 'Remove columns above missing threshold', destructive: true, needsCols: false },
  { id: 'fill_mean', label: 'Fill missing numeric values with mean', destructive: false, needsCols: true },
  { id: 'fill_median', label: 'Fill missing numeric values with median', destructive: false, needsCols: true },
  { id: 'fill_mode', label: 'Fill missing values with mode', destructive: false, needsCols: true },
  { id: 'fill_custom', label: 'Fill missing values with custom value', destructive: false, needsCols: true },
  { id: 'rename_column', label: 'Rename column', destructive: false, needsCols: true },
  { id: 'drop_columns', label: 'Remove selected columns', destructive: true, needsCols: true },
  { id: 'trim_whitespace', label: 'Trim whitespace', destructive: false, needsCols: true },
  { id: 'text_lower', label: 'Convert text to lowercase', destructive: false, needsCols: true },
  { id: 'text_upper', label: 'Convert text to uppercase', destructive: false, needsCols: true },
  { id: 'text_title', label: 'Convert text to title case', destructive: false, needsCols: true },
  { id: 'convert_type', label: 'Convert column data type', destructive: false, needsCols: true },
  { id: 'parse_dates', label: 'Parse date column', destructive: false, needsCols: true },
  { id: 'remove_outliers', label: 'Remove numeric outliers (IQR)', destructive: true, needsCols: true },
  { id: 'remove_filtered_rows', label: 'Filter and remove matching rows', destructive: true, needsCols: false },
]

export function CleaningPage() {
  return (
    <DatasetLayout>
      {({ dataset }) => (
        <CleaningContent
          datasetId={dataset.id}
          versionNumber={dataset.active_version_number}
          schema={dataset.columns_schema}
        />
      )}
    </DatasetLayout>
  )
}

function CleaningContent({
  datasetId,
  versionNumber,
  schema,
}: {
  datasetId: string
  versionNumber: number
  schema: ColumnSchema[]
}) {
  const queryClient = useQueryClient()
  const [operation, setOperation] = useState('remove_duplicates')
  const [selectedCols, setSelectedCols] = useState<string[]>([])
  const [newName, setNewName] = useState('')
  const [customFill, setCustomFill] = useState('')
  const [thresholdPct, setThresholdPct] = useState(50)
  const [targetType, setTargetType] = useState('float')
  const [invalidDatePolicy, setInvalidDatePolicy] = useState('null')
  const [iqrMultiplier, setIqrMultiplier] = useState(1.5)
  const [filters, setFilters] = useState<FilterCondition[]>([])
  const [preview, setPreview] = useState<CleaningPreview | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [confirmOpen, setConfirmOpen] = useState(false)

  const opMeta = OPERATIONS.find((o) => o.id === operation) || OPERATIONS[0]

  const versionsQuery = useQuery({
    queryKey: ['versions', datasetId],
    queryFn: () => rowhouseApi.listVersions(datasetId),
  })

  const buildPayload = () => {
    const parameters: Record<string, unknown> = {}
    if (operation === 'rename_column') parameters.new_name = newName
    if (operation === 'fill_custom') parameters.value = customFill
    if (operation === 'drop_high_missing_columns') parameters.threshold_pct = thresholdPct
    if (operation === 'convert_type') parameters.target_type = targetType
    if (operation === 'parse_dates') parameters.invalid_policy = invalidDatePolicy
    if (operation === 'remove_outliers') parameters.multiplier = iqrMultiplier
    return { operation, columns: selectedCols, parameters, filters: operation === 'remove_filtered_rows' ? filters : [] }
  }

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['dataset', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['versions', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['dashboard', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['profile', datasetId] })
    queryClient.invalidateQueries({ queryKey: ['rows', datasetId] })
  }

  const previewMutation = useMutation({
    mutationFn: () => rowhouseApi.previewCleaning(datasetId, buildPayload()),
    onSuccess: (res) => {
      setPreview(res)
      setError(null)
    },
    onError: (err) => {
      setPreview(null)
      setError(err instanceof Error ? err.message : 'Preview failed.')
    },
  })

  const applyMutation = useMutation({
    mutationFn: () => rowhouseApi.applyCleaning(datasetId, buildPayload()),
    onSuccess: (res) => {
      invalidateAll()
      setPreview(null)
      setConfirmOpen(false)
      setError(null)
      setNotice(`Applied "${res.summary.operation_label}" — created v${res.version.version_number}.`)
    },
    onError: (err) => {
      setConfirmOpen(false)
      setError(err instanceof Error ? err.message : 'Failed to apply cleaning operation.')
    },
  })

  const undoMutation = useMutation({
    mutationFn: () => rowhouseApi.undoCleaning(datasetId),
    onSuccess: (res) => {
      invalidateAll()
      setNotice(`Undid last change — restored v${res.version.version_number}.`)
    },
    onError: (err) => setError(err instanceof Error ? err.message : 'Cannot undo.'),
  })

  const resetMutation = useMutation({
    mutationFn: () => rowhouseApi.resetDataset(datasetId),
    onSuccess: () => {
      invalidateAll()
      setNotice('Reset dataset back to the original imported version (v1).')
    },
    onError: (err) => setError(err instanceof Error ? err.message : 'Failed to reset dataset.'),
  })

  const restoreMutation = useMutation({
    mutationFn: (versionId: string) => rowhouseApi.restoreVersion(datasetId, versionId),
    onSuccess: (res) => {
      invalidateAll()
      setNotice(`Restored dataset to v${res.version.version_number}.`)
    },
  })

  const toggleColumn = (name: string) => {
    const single = ['rename_column', 'convert_type', 'remove_outliers'].includes(operation)
    if (single) {
      setSelectedCols([name])
    } else {
      setSelectedCols((prev) =>
        prev.includes(name) ? prev.filter((c) => c !== name) : [...prev, name],
      )
    }
  }

  const versions = versionsQuery.data || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Data Cleaning</h1>
          <p className="mt-1 text-[13px] text-ink-secondary">
            Preview changes without modifying data. Every applied operation creates a recoverable version (active: v{versionNumber}).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => undoMutation.mutate()}
            disabled={versionNumber <= 1 || undoMutation.isPending}
          >
            <Undo2 className="h-3.5 w-3.5" />
            Undo
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => resetMutation.mutate()}
            disabled={versionNumber <= 1 || resetMutation.isPending}
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset original
          </Button>
        </div>
      </div>

      {notice && (
        <p className="rounded-[6px] border border-success/25 bg-success-soft px-3 py-2 text-xs text-success">
          {notice}
        </p>
      )}
      {error && <ErrorState title="Cleaning error" message={error} />}

      <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
        {/* Cleaning form + preview */}
        <div className="space-y-4 min-w-0">
          <Panel className="p-5 space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="cleaning-op" className="text-xs font-medium text-ink">
                Cleaning operation
              </label>
              <Select
                id="cleaning-op"
                value={operation}
                onChange={(e) => {
                  setOperation(e.target.value)
                  setSelectedCols([])
                  setPreview(null)
                  setError(null)
                }}
              >
                {OPERATIONS.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </div>

            {operation !== 'drop_high_missing_columns' && operation !== 'remove_filtered_rows' && (
              <div className="space-y-1.5">
                <p className="text-xs font-medium text-ink">
                  Columns {opMeta.needsCols ? '(required)' : '(optional — defaults to all columns)'}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {schema.map((col) => {
                    const active = selectedCols.includes(col.name)
                    return (
                      <button
                        key={col.name}
                        type="button"
                        onClick={() => toggleColumn(col.name)}
                        className={cn(
                          'rounded-[4px] border px-2.5 py-1 text-xs transition-colors cursor-pointer',
                          active
                            ? 'border-accent bg-accent text-white'
                            : 'border-border bg-surface text-ink hover:bg-muted',
                        )}
                      >
                        {col.name}
                        <span className={cn('ml-1.5 font-mono text-[10px]', active ? 'text-white/80' : 'text-ink-secondary')}>
                          {col.dtype}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {operation === 'rename_column' && (
              <div className="space-y-1.5 max-w-sm">
                <label htmlFor="rename-new" className="text-xs font-medium text-ink">New column name</label>
                <Input id="rename-new" value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="e.g., total_revenue" />
              </div>
            )}

            {operation === 'fill_custom' && (
              <div className="space-y-1.5 max-w-sm">
                <label htmlFor="fill-val" className="text-xs font-medium text-ink">Custom fill value</label>
                <Input id="fill-val" value={customFill} onChange={(e) => setCustomFill(e.target.value)} placeholder="e.g., Unknown or 0" />
              </div>
            )}

            {operation === 'drop_high_missing_columns' && (
              <div className="space-y-1.5 max-w-xs">
                <label htmlFor="miss-thresh" className="text-xs font-medium text-ink">Missing threshold (%)</label>
                <Input id="miss-thresh" type="number" min={1} max={100} value={thresholdPct} onChange={(e) => setThresholdPct(Number(e.target.value) || 50)} />
              </div>
            )}

            {operation === 'convert_type' && (
              <div className="space-y-1.5 max-w-xs">
                <label htmlFor="target-type" className="text-xs font-medium text-ink">Target data type</label>
                <Select id="target-type" value={targetType} onChange={(e) => setTargetType(e.target.value)}>
                  <option value="integer">Integer</option>
                  <option value="float">Float / decimal</option>
                  <option value="string">Text / string</option>
                  <option value="boolean">Boolean</option>
                  <option value="date">Date</option>
                </Select>
              </div>
            )}

            {operation === 'parse_dates' && (
              <div className="space-y-1.5 max-w-xs">
                <label htmlFor="date-policy" className="text-xs font-medium text-ink">Invalid date handling</label>
                <Select id="date-policy" value={invalidDatePolicy} onChange={(e) => setInvalidDatePolicy(e.target.value)}>
                  <option value="null">Set invalid dates to empty</option>
                  <option value="drop">Drop rows with invalid dates</option>
                </Select>
              </div>
            )}

            {operation === 'remove_outliers' && (
              <div className="space-y-1.5 max-w-xs">
                <label htmlFor="iqr-mult" className="text-xs font-medium text-ink">IQR multiplier (default 1.5)</label>
                <Input id="iqr-mult" type="number" step="0.1" min={0.5} max={5} value={iqrMultiplier} onChange={(e) => setIqrMultiplier(Number(e.target.value) || 1.5)} />
              </div>
            )}

            {operation === 'remove_filtered_rows' && (
              <FilterBuilder columns={schema} filters={filters} onChange={setFilters} compact />
            )}

            <div className="flex flex-wrap items-center gap-2 pt-2">
              <Button variant="secondary" onClick={() => previewMutation.mutate()} disabled={previewMutation.isPending}>
                <Eye className="h-3.5 w-3.5" />
                {previewMutation.isPending ? 'Previewing...' : 'Preview change'}
              </Button>
              <Button
                variant="primary"
                disabled={!preview || applyMutation.isPending}
                onClick={() => (opMeta.destructive ? setConfirmOpen(true) : applyMutation.mutate())}
              >
                <Wand2 className="h-3.5 w-3.5" />
                Apply & create new version
              </Button>
            </div>
          </Panel>

          {/* Preview result */}
          {preview && (
            <Panel className="p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-ink">Preview: {preview.operation_label}</h2>
                  <p className="mt-0.5 text-[13px] text-ink-secondary">{preview.summary}</p>
                </div>
                <span className="rounded-[4px] border border-border bg-muted px-2 py-0.5 text-[11px] text-ink-secondary">
                  Not applied yet
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs tabular-nums">
                <div className="rounded-[6px] bg-muted/60 p-2.5">
                  <p className="text-ink-secondary">Rows</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {formatNumber(preview.before.row_count)} → {formatNumber(preview.after.row_count)}
                  </p>
                </div>
                <div className="rounded-[6px] bg-muted/60 p-2.5">
                  <p className="text-ink-secondary">Columns</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {preview.before.column_count} → {preview.after.column_count}
                  </p>
                </div>
                <div className="rounded-[6px] bg-muted/60 p-2.5">
                  <p className="text-ink-secondary">Missing cells</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {formatNumber(preview.before.missing_count)} → {formatNumber(preview.after.missing_count)}
                  </p>
                </div>
              </div>
              <div className="overflow-x-auto rounded-[6px] border border-border">
                <table className="w-full text-left text-xs">
                  <thead className="bg-muted border-b border-border">
                    <tr>
                      {preview.preview_columns.map((col) => (
                        <th key={col} className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border bg-surface">
                    {preview.preview_rows.map((r, i) => (
                      <tr key={i}>
                        {preview.preview_columns.map((col) => (
                          <td key={col} className="whitespace-nowrap px-3 py-1.5 text-ink-secondary tabular-nums">
                            {r[col] === null || r[col] === undefined ? '—' : String(r[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          )}
        </div>

        {/* Version history */}
        <Panel className="p-4 h-fit space-y-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-accent" />
            <h2 className="text-sm font-semibold text-ink">Version history</h2>
          </div>
          {versionsQuery.isLoading ? (
            <LoadingState label="Loading versions..." className="py-6" />
          ) : (
            <ul className="space-y-2 max-h-[540px] overflow-y-auto">
              {versions.map((ver) => (
                <li
                  key={ver.id}
                  className={cn(
                    'rounded-[6px] border p-3 text-xs space-y-1.5',
                    ver.is_active ? 'border-accent bg-accent/5' : 'border-border bg-surface',
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink">v{ver.version_number}</span>
                    {ver.is_active && (
                      <span className="text-[10px] font-medium text-accent">Active</span>
                    )}
                  </div>
                  <p className="font-medium text-ink">{ver.operation_label}</p>
                  <p className="text-ink-secondary tabular-nums">
                    {formatNumber(ver.row_count)} rows · {ver.column_count} cols · {formatRelativeDate(ver.created_at)}
                  </p>
                  <div className="flex items-center gap-1.5 pt-1">
                    {!ver.is_active && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => restoreMutation.mutate(ver.id)}
                        disabled={restoreMutation.isPending}
                      >
                        Restore
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        void rowhouseApi.exportDataset(datasetId, { scope: 'version', version_id: ver.id })
                      }
                    >
                      <Download className="h-3 w-3" />
                      CSV
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        onConfirm={() => applyMutation.mutate()}
        title={`Apply "${opMeta.label}"?`}
        description={preview ? `${preview.summary} A new version will be created; your original dataset remains intact.` : 'Confirm applying this cleaning operation.'}
        confirmLabel="Apply cleaning"
        loading={applyMutation.isPending}
      />
    </div>
  )
}
