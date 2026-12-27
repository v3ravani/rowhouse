import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, RefreshCw } from 'lucide-react'
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { rowhouseApi } from '../api/rowhouse'
import { Button } from '../components/ui/Button'
import { ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import { formatNumber, formatPercent } from '../utils/format'
import { DatasetLayout } from './DatasetLayout'

function corrBg(val: number | null): string {
  if (val === null) return '#F1F2EC'
  const abs = Math.abs(val)
  if (val >= 0) {
    return `rgba(64, 93, 112, ${Math.min(0.85, 0.08 + abs * 0.72)})`
  }
  return `rgba(155, 58, 50, ${Math.min(0.75, 0.08 + abs * 0.65)})`
}

export function ProfilePage() {
  return (
    <DatasetLayout
      topBarActions={({ dataset }) => (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void rowhouseApi.exportDataset(dataset.id, { scope: 'profile' })}
        >
          <Download className="h-3.5 w-3.5" />
          Export profile JSON
        </Button>
      )}
    >
      {({ dataset }) => (
        <ProfileContent datasetId={dataset.id} versionNumber={dataset.active_version_number} />
      )}
    </DatasetLayout>
  )
}

function ProfileContent({ datasetId, versionNumber }: { datasetId: string; versionNumber: number }) {
  const queryClient = useQueryClient()
  const profileQuery = useQuery({
    queryKey: ['profile', datasetId, versionNumber],
    queryFn: () => rowhouseApi.getProfile(datasetId),
  })

  const refreshMutation = useMutation({
    mutationFn: () => rowhouseApi.refreshProfile(datasetId),
    onSuccess: (data) => {
      queryClient.setQueryData(['profile', datasetId, versionNumber], data)
    },
  })

  const profile = profileQuery.data

  if (profileQuery.isLoading) return <LoadingState label="Profiling dataset columns and distributions..." />
  if (profileQuery.isError || !profile) {
    return (
      <ErrorState
        message={profileQuery.error instanceof Error ? profileQuery.error.message : 'Could not load dataset profile.'}
        onRetry={() => void profileQuery.refetch()}
      />
    )
  }

  const { summary, columns, correlations } = profile

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Data Profile</h1>
          <p className="mt-1 text-[13px] text-ink-secondary tabular-nums">
            Deterministic statistical profile for version v{profile.dataset_version_number}.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => refreshMutation.mutate()}
          disabled={refreshMutation.isPending}
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshMutation.isPending ? 'animate-spin' : ''}`} />
          Recompute profile
        </Button>
      </div>

      {/* Dataset summary metrics */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Panel className="p-4">
          <p className="text-xs font-medium text-ink-secondary">Data quality score</p>
          <p className="mt-1 text-[22px] font-semibold text-ink tabular-nums">
            {summary.quality_score}/100
          </p>
          <p className="mt-0.5 text-[11px] text-ink-secondary">{summary.quality_label}</p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs font-medium text-ink-secondary">Rows & columns</p>
          <p className="mt-1 text-[22px] font-semibold text-ink tabular-nums">
            {formatNumber(summary.total_rows)} × {summary.total_columns}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-secondary tabular-nums">
            {summary.numeric_columns} num · {summary.categorical_columns} cat · {summary.date_columns} date
          </p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs font-medium text-ink-secondary">Missing values</p>
          <p className="mt-1 text-[22px] font-semibold text-ink tabular-nums">
            {formatPercent(summary.missing_value_percentage, 2)}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-secondary tabular-nums">
            {formatNumber(summary.missing_value_count)} empty cells
          </p>
        </Panel>
        <Panel className="p-4">
          <p className="text-xs font-medium text-ink-secondary">Duplicates & outliers</p>
          <p className="mt-1 text-[22px] font-semibold text-ink tabular-nums">
            {formatNumber(summary.duplicate_row_count)} dup
          </p>
          <p className="mt-0.5 text-[11px] text-ink-secondary tabular-nums">
            {formatNumber(summary.total_outlier_count)} IQR outliers detected
          </p>
        </Panel>
      </div>

      {/* Column profiles */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-ink">Column statistics</h2>
        <div className="grid gap-4 lg:grid-cols-2">
          {columns.map((col) => (
            <Panel key={col.name} className="p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="truncate text-[14px] font-semibold text-ink">{col.name}</h3>
                  <p className="mt-0.5 text-xs text-ink-secondary tabular-nums">
                    {formatNumber(col.non_null_count)} non-null · {formatNumber(col.missing_count)} missing (
                    {formatPercent(col.missing_percentage, 1)}) · {formatNumber(col.unique_count)} unique
                  </p>
                </div>
                <span className="rounded-[4px] border border-border bg-muted px-2 py-0.5 font-mono text-[11px] text-ink-secondary shrink-0">
                  {col.dtype}
                </span>
              </div>

              {col.numeric && (
                <>
                  <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 text-xs tabular-nums">
                    {[
                      ['Min', col.numeric.min],
                      ['Q1', col.numeric.q1],
                      ['Median', col.numeric.median],
                      ['Mean', col.numeric.mean],
                      ['Q3', col.numeric.q3],
                      ['Max', col.numeric.max],
                    ].map(([label, val]) => (
                      <div key={String(label)} className="rounded-[4px] bg-muted/60 px-2 py-1.5">
                        <p className="text-[10px] uppercase text-ink-secondary">{label}</p>
                        <p className="font-medium text-ink">{formatNumber(Number(val))}</p>
                      </div>
                    ))}
                  </div>
                  {col.numeric.histogram.length > 0 && (
                    <div className="h-28">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={col.numeric.histogram} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                          <XAxis dataKey="bin" hide />
                          <YAxis hide />
                          <Tooltip
                            contentStyle={{
                              backgroundColor: '#FFFFFF',
                              border: '1px solid #DADDD6',
                              borderRadius: '6px',
                              fontSize: '11px',
                            }}
                          />
                          <Bar dataKey="count" fill="#405D70" radius={[2, 2, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                  <p className="text-[11px] text-ink-secondary tabular-nums">
                    Std: {formatNumber(col.numeric.std)} · Negative: {formatNumber(col.numeric.negative_count)} ·
                    Zeros: {formatNumber(col.numeric.zero_count)} · Outliers ({col.numeric.outlier_method}):{' '}
                    <strong className="text-ink">{formatNumber(col.numeric.outlier_count)}</strong>
                  </p>
                </>
              )}

              {col.categorical && col.categorical.top_categories.length > 0 && (
                <div className="space-y-1.5">
                  {col.categorical.top_categories.slice(0, 5).map((cat) => (
                    <div key={cat.value} className="space-y-0.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-ink">{cat.value}</span>
                        <span className="text-ink-secondary tabular-nums shrink-0">
                          {formatNumber(cat.count)} ({formatPercent(cat.percentage, 1)})
                        </span>
                      </div>
                      <div className="h-1.5 rounded-full bg-muted overflow-hidden">
                        <div
                          className="h-full bg-accent-soft"
                          style={{ width: `${Math.min(100, cat.percentage)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {col.date && (
                <div className="space-y-2 text-xs text-ink-secondary tabular-nums">
                  <p>
                    Range: <strong className="text-ink">{col.date.earliest_date}</strong> to{' '}
                    <strong className="text-ink">{col.date.latest_date}</strong> ({formatNumber(col.date.date_range_days)} days)
                  </p>
                  {col.date.distribution.length > 0 && (
                    <div className="h-24">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={col.date.distribution} margin={{ top: 4, right: 16, left: 16, bottom: 0 }}>
                          <XAxis dataKey="period" tick={{ fontSize: 10, fill: '#626862' }} minTickGap={16} />
                          <YAxis hide />
                          <Tooltip />
                          <Bar dataKey="count" fill="#8BA5B0" radius={[2, 2, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </div>
              )}

              {col.text && (
                <div className="text-xs text-ink-secondary tabular-nums space-y-1">
                  <p>
                    Length: min {col.text.min_length} · avg {col.text.avg_length} · max {col.text.max_length} chars
                  </p>
                  {col.text.common_values.length > 0 && (
                    <p className="truncate">
                      Sample values: {col.text.common_values.slice(0, 3).map((v) => v.value).join(', ')}
                    </p>
                  )}
                </div>
              )}
            </Panel>
          ))}
        </div>
      </div>

      {/* Correlation heatmap */}
      {correlations.columns.length >= 2 && (
        <Panel className="p-4 space-y-3">
          <div>
            <h2 className="text-sm font-semibold text-ink">Numeric correlation matrix</h2>
            <p className="mt-0.5 text-xs text-ink-secondary">{correlations.note}</p>
          </div>
          <div className="overflow-x-auto">
            <table className="border-collapse text-xs">
              <thead>
                <tr>
                  <th className="p-2" />
                  {correlations.columns.map((c) => (
                    <th key={c} className="px-2 py-1.5 text-left font-medium text-ink-secondary whitespace-nowrap">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {correlations.columns.map((rowCol, i) => (
                  <tr key={rowCol}>
                    <td className="pr-3 py-1.5 font-medium text-ink whitespace-nowrap">{rowCol}</td>
                    {correlations.matrix[i].map((val, j) => {
                      const high = val !== null && Math.abs(val) >= 0.55
                      return (
                        <td
                          key={`${rowCol}-${j}`}
                          className="min-w-[74px] border border-surface px-2 py-2 text-center font-mono tabular-nums"
                          style={{
                            backgroundColor: corrBg(val),
                            color: high ? '#FFFFFF' : '#202321',
                          }}
                        >
                          {val === null ? '—' : val.toFixed(2)}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  )
}
