import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, ExternalLink, RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { rowhouseApi } from '../api/rowhouse'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { FilterBuilder } from '../components/data/FilterBuilder'
import { Button } from '../components/ui/Button'
import { ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { DashboardKpi, FilterCondition } from '../types/api'
import { formatCompactNumber, formatNumber, formatPercent } from '../utils/format'
import { DatasetLayout } from './DatasetLayout'

function formatKpiValue(kpi: DashboardKpi): string {
  if (kpi.format === 'percent') return formatPercent(kpi.value, 2)
  if (kpi.format === 'integer') return formatNumber(kpi.value, 0)
  return Math.abs(kpi.value) >= 100_000 ? formatCompactNumber(kpi.value) : formatNumber(kpi.value)
}

export function OverviewPage() {
  const queryClient = useQueryClient()
  const [draftFilters, setDraftFilters] = useState<FilterCondition[]>([])
  const [appliedFilters, setAppliedFilters] = useState<FilterCondition[]>([])

  return (
    <DatasetLayout
      topBarActions={({ dataset }) => (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void rowhouseApi.exportDataset(dataset.id, { scope: 'current' })}
        >
          <Download className="h-3.5 w-3.5" />
          Export CSV
        </Button>
      )}
    >
      {({ dataset }) => (
        <OverviewContent
          datasetId={dataset.id}
          datasetName={dataset.name}
          versionNumber={dataset.active_version_number}
          isSample={dataset.is_sample}
          columns={dataset.columns_schema}
          draftFilters={draftFilters}
          appliedFilters={appliedFilters}
          onDraftFiltersChange={setDraftFilters}
          onApplyFilters={() => setAppliedFilters(draftFilters)}
          onResetFilters={() => {
            setDraftFilters([])
            setAppliedFilters([])
          }}
          onDeleteSaved={(chartId) => {
            void rowhouseApi.deleteChart(chartId).then(() => {
              queryClient.invalidateQueries({ queryKey: ['dashboard', dataset.id] })
            })
          }}
        />
      )}
    </DatasetLayout>
  )
}

function OverviewContent({
  datasetId,
  datasetName,
  versionNumber,
  isSample,
  columns,
  draftFilters,
  appliedFilters,
  onDraftFiltersChange,
  onApplyFilters,
  onResetFilters,
  onDeleteSaved,
}: {
  datasetId: string
  datasetName: string
  versionNumber: number
  isSample: boolean
  columns: { name: string; dtype: 'integer' | 'float' | 'boolean' | 'date' | 'datetime' | 'categorical' | 'text' | 'unknown'; nullable: boolean; non_null_count: number; missing_count: number; unique_count: number; sample_values: unknown[] }[]
  draftFilters: FilterCondition[]
  appliedFilters: FilterCondition[]
  onDraftFiltersChange: (f: FilterCondition[]) => void
  onApplyFilters: () => void
  onResetFilters: () => void
  onDeleteSaved: (chartId: string) => void
}) {
  const queryClient = useQueryClient()
  const dashboardQuery = useQuery({
    queryKey: ['dashboard', datasetId, versionNumber, appliedFilters],
    queryFn: () =>
      appliedFilters.length > 0
        ? rowhouseApi.generateDashboard(datasetId, appliedFilters)
        : rowhouseApi.getDashboard(datasetId),
  })

  const refreshMutation = useMutation({
    mutationFn: () =>
      appliedFilters.length > 0
        ? rowhouseApi.generateDashboard(datasetId, appliedFilters)
        : rowhouseApi.getDashboard(datasetId),
    onSuccess: (data) => {
      queryClient.setQueryData(['dashboard', datasetId, versionNumber, appliedFilters], data)
    },
  })

  const data = dashboardQuery.data

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">{datasetName}</h1>
            <span className="rounded-[4px] border border-border bg-muted px-1.5 py-0.5 font-mono text-[11px] text-ink-secondary">
              v{versionNumber}
            </span>
            {isSample && (
              <span className="rounded-[4px] border border-border bg-surface px-1.5 py-0.5 text-[11px] text-ink-secondary">
                Synthetic sample
              </span>
            )}
          </div>
          <p className="mt-1 text-[13px] text-ink-secondary tabular-nums">
            {data
              ? appliedFilters.length > 0
                ? `Showing ${formatNumber(data.filtered_rows)} of ${formatNumber(data.total_rows)} rows after filters.`
                : `Automatically computed across ${formatNumber(data.total_rows)} rows.`
              : 'Automatic schema-aware overview.'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => refreshMutation.mutate()}
            disabled={refreshMutation.isPending}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshMutation.isPending ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Link to={`/datasets/${datasetId}/ask`}>
            <Button variant="primary" size="sm">Ask Data</Button>
          </Link>
        </div>
      </div>

      {/* Shared dashboard filters */}
      <Panel className="p-4">
        <FilterBuilder
          columns={columns}
          filters={draftFilters}
          onChange={(next) => {
            onDraftFiltersChange(next)
            if (next.length === 0 && appliedFilters.length > 0) {
              onResetFilters()
            }
          }}
          onApply={onApplyFilters}
          compact
        />
      </Panel>

      {dashboardQuery.isLoading ? (
        <LoadingState label="Computing KPIs and visualizations..." />
      ) : dashboardQuery.isError || !data ? (
        <ErrorState
          message={dashboardQuery.error instanceof Error ? dashboardQuery.error.message : 'Failed to load dashboard.'}
          onRetry={() => void dashboardQuery.refetch()}
        />
      ) : (
        <>
          {/* KPI strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {data.kpis.map((kpi) => (
              <Panel key={kpi.id} className="p-4">
                <p className="text-xs font-medium text-ink-secondary truncate" title={kpi.label}>
                  {kpi.label}
                </p>
                <p className="mt-1.5 text-[22px] font-semibold tracking-[-0.02em] text-ink tabular-nums">
                  {formatKpiValue(kpi)}
                </p>
                {kpi.subtitle && (
                  <p className="mt-1 text-[11px] text-ink-secondary tabular-nums">{kpi.subtitle}</p>
                )}
              </Panel>
            ))}
          </div>

          {/* Saved charts */}
          {data.saved_charts.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink">Saved charts</h2>
                <Link
                  to={`/datasets/${datasetId}/charts`}
                  className="text-xs font-medium text-accent hover:underline"
                >
                  Open Chart Builder
                </Link>
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                {data.saved_charts.map((item) =>
                  item.computed ? (
                    <ChartRenderer
                      key={item.id}
                      chart={item.computed}
                      showExport
                      headerActions={
                        <>
                          <Link
                            to={`/datasets/${datasetId}/charts?chartId=${item.id}`}
                            title="Edit in Chart Builder"
                            aria-label={`Edit ${item.title} in Chart Builder`}
                            className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                          </Link>
                          <button
                            type="button"
                            title="Export chart data CSV"
                            aria-label={`Export data for ${item.title}`}
                            onClick={() => void rowhouseApi.exportChartData(item.id, `${item.title}.csv`)}
                            className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                          >
                            <Download className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            title="Delete saved chart"
                            aria-label={`Delete ${item.title}`}
                            onClick={() => onDeleteSaved(item.id)}
                            className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-danger-soft hover:text-danger"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </>
                      }
                    />
                  ) : (
                    <Panel key={item.id} className="p-4">
                      <p className="text-sm font-medium text-ink">{item.title}</p>
                      <p className="mt-1 text-xs text-danger">{item.error || 'Could not compute chart.'}</p>
                    </Panel>
                  ),
                )}
              </div>
            </div>
          )}

          {/* Auto charts */}
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Automatic overview charts</h2>
            <div className="grid gap-4 lg:grid-cols-2">
              {data.auto_charts.map((item, idx) => (
                <div
                  key={item.id}
                  className={
                    data.auto_charts.length % 2 === 1 && idx === 0
                      ? 'lg:col-span-2'
                      : undefined
                  }
                >
                  <ChartRenderer
                    chart={item.chart}
                    subtitle={item.reason}
                    showExport
                  />
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
