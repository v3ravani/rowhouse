import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, Download, Save, Sparkles, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { rowhouseApi } from '../api/rowhouse'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { FilterBuilder } from '../components/data/FilterBuilder'
import { Button } from '../components/ui/Button'
import { Input, Select } from '../components/ui/Field'
import { ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type {
  AggregationType,
  ChartSpecification,
  ChartType,
  ColumnSchema,
  ComputedChart,
  DateGranularity,
} from '../types/api'
import { DatasetLayout } from './DatasetLayout'

const CHART_TYPES: { value: ChartType; label: string }[] = [
  { value: 'bar', label: 'Bar chart' },
  { value: 'horizontal_bar', label: 'Horizontal bar' },
  { value: 'line', label: 'Line chart' },
  { value: 'area', label: 'Area chart' },
  { value: 'donut', label: 'Donut chart' },
  { value: 'scatter', label: 'Scatter plot' },
  { value: 'histogram', label: 'Histogram' },
]

function makeDefaultSpec(schema: ColumnSchema[]): ChartSpecification {
  const numeric = schema.find((c) => c.dtype === 'integer' || c.dtype === 'float')?.name || ''
  const category =
    schema.find((c) => c.dtype === 'categorical')?.name ||
    schema.find((c) => c.dtype === 'date' || c.dtype === 'datetime')?.name ||
    schema[0]?.name ||
    ''
  return {
    chart_type: 'bar',
    title: numeric && category ? `${numeric.replace('_', ' ')} by ${category.replace('_', ' ')}` : 'New Chart',
    x: category || null,
    y: numeric || null,
    group_by: null,
    aggregation: numeric ? 'sum' : 'count',
    date_granularity: 'month',
    sort: 'value_desc',
    limit: 12,
    bins: 15,
    filters: [],
    palette: 'rowhouse',
    show_legend: true,
  }
}

export function ChartBuilderPage() {
  return (
    <DatasetLayout>
      {({ dataset, aiConfigured }) => (
        <ChartBuilderContent
          datasetId={dataset.id}
          schema={dataset.columns_schema}
          aiConfigured={aiConfigured}
        />
      )}
    </DatasetLayout>
  )
}

function ChartBuilderContent({
  datasetId,
  schema,
  aiConfigured,
}: {
  datasetId: string
  schema: ColumnSchema[]
  aiConfigured: boolean
}) {
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const editChartId = searchParams.get('chartId')

  const [spec, setSpec] = useState<ChartSpecification>(() => makeDefaultSpec(schema))
  const [previewData, setPreviewData] = useState<ComputedChart | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [aiPrompt, setAiPrompt] = useState('')
  const [feedback, setFeedback] = useState<string | null>(null)

  const numericCols = schema.filter((c) => c.dtype === 'integer' || c.dtype === 'float')
  const savedQuery = useQuery({
    queryKey: ['charts', datasetId],
    queryFn: () => rowhouseApi.listCharts(datasetId),
  })
  const recommendationsQuery = useQuery({
    queryKey: ['chart-recommendations', datasetId],
    queryFn: () => rowhouseApi.aiRecommendations(datasetId, false),
  })

  useEffect(() => {
    if (!editChartId) return
    void rowhouseApi
      .getChart(editChartId)
      .then((chart) => {
        setSpec(chart.chart_specification)
        if (chart.computed) setPreviewData(chart.computed)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load chart.'))
  }, [editChartId])

  const previewMutation = useMutation({
    mutationFn: (nextSpec: ChartSpecification) => rowhouseApi.previewChart(datasetId, nextSpec),
    onSuccess: (computed) => {
      setPreviewData(computed)
      setError(null)
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : 'Invalid chart configuration.')
    },
  })

  useEffect(() => {
    if (schema.length === 0) return
    previewMutation.mutate(spec)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetId])

  const saveMutation = useMutation({
    mutationFn: () =>
      editChartId
        ? rowhouseApi.updateChart(editChartId, {
            title: spec.title,
            chart_specification: spec,
            show_on_dashboard: true,
          })
        : rowhouseApi.createChart(datasetId, {
            title: spec.title,
            chart_specification: spec,
            show_on_dashboard: true,
          }),
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ['charts', datasetId] })
      queryClient.invalidateQueries({ queryKey: ['dashboard', datasetId] })
      setSearchParams({ chartId: saved.id })
      setFeedback('Chart saved to dashboard.')
      setTimeout(() => setFeedback(null), 3000)
    },
    onError: (err) => setError(err instanceof Error ? err.message : 'Failed to save chart.'),
  })

  const aiChartMutation = useMutation({
    mutationFn: () => rowhouseApi.aiChart(datasetId, aiPrompt.trim(), spec.filters),
    onSuccess: (res) => {
      setSpec(res.spec)
      setPreviewData(res.chart)
      setError(null)
      setFeedback(`Generated with Adaption (${res.model || 'model'}). Review and save below.`)
    },
    onError: (err) => setError(err instanceof Error ? err.message : 'Could not generate chart from prompt.'),
  })

  const duplicateMutation = useMutation({
    mutationFn: (id: string) => rowhouseApi.duplicateChart(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['charts', datasetId] }),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => rowhouseApi.deleteChart(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ['charts', datasetId] })
      queryClient.invalidateQueries({ queryKey: ['dashboard', datasetId] })
      if (editChartId === id) setSearchParams({})
    },
  })

  const isHistogram = spec.chart_type === 'histogram'
  const isScatter = spec.chart_type === 'scatter'
  const xMeta = schema.find((c) => c.name === spec.x)
  const isDateX = xMeta?.dtype === 'date' || xMeta?.dtype === 'datetime'

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Chart Builder</h1>
          <p className="mt-1 text-[13px] text-ink-secondary">
            Configure deterministic visualizations manually or describe a chart with Adaption.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {editChartId && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setSearchParams({})
                const next = makeDefaultSpec(schema)
                setSpec(next)
                previewMutation.mutate(next)
              }}
            >
              New chart
            </Button>
          )}
          <Button
            variant="primary"
            size="sm"
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending || !spec.title.trim()}
          >
            <Save className="h-3.5 w-3.5" />
            {editChartId ? 'Update chart' : 'Save to dashboard'}
          </Button>
        </div>
      </div>

      {/* Natural-language chart prompt */}
      <Panel className="p-4">
        <form
          className="flex flex-col gap-2 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault()
            if (!aiPrompt.trim()) return
            aiChartMutation.mutate()
          }}
        >
          <Input
            aria-label="Describe chart with Adaption"
            placeholder={
              aiConfigured
                ? 'Ask Adaption to build a chart (e.g., "Show monthly profit as a line chart")'
                : 'Configure ADAPTION_API_KEY in .env to enable natural-language charts'
            }
            value={aiPrompt}
            onChange={(e) => setAiPrompt(e.target.value)}
            disabled={!aiConfigured || aiChartMutation.isPending}
          />
          <Button
            type="submit"
            variant="secondary"
            disabled={!aiConfigured || !aiPrompt.trim() || aiChartMutation.isPending}
          >
            <Sparkles className="h-3.5 w-3.5 text-accent" />
            {aiChartMutation.isPending ? 'Generating...' : 'Generate chart'}
          </Button>
        </form>
        {feedback && <p className="mt-2 text-xs text-success">{feedback}</p>}
      </Panel>

      {error && <ErrorState title="Chart error" message={error} />}

      <div className="grid gap-5 lg:grid-cols-[340px_1fr]">
        {/* Controls */}
        <Panel className="p-4 space-y-4 h-fit">
          <div className="space-y-1.5">
            <label htmlFor="chart-title" className="text-xs font-medium text-ink">
              Chart title
            </label>
            <Input
              id="chart-title"
              value={spec.title}
              onChange={(e) => setSpec((s) => ({ ...s, title: e.target.value }))}
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="chart-type" className="text-xs font-medium text-ink">
              Chart type
            </label>
            <Select
              id="chart-type"
              value={spec.chart_type}
              onChange={(e) => {
                const nextType = e.target.value as ChartType
                setSpec((s) => ({
                  ...s,
                  chart_type: nextType,
                  x: nextType === 'histogram' || nextType === 'scatter' ? numericCols[0]?.name || s.x : s.x,
                  y: nextType === 'scatter' ? numericCols[1]?.name || numericCols[0]?.name || s.y : s.y,
                }))
              }}
            >
              {CHART_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="chart-x" className="text-xs font-medium text-ink">
              {isHistogram ? 'Numeric column' : isScatter ? 'X-axis (numeric)' : 'X-axis / Category'}
            </label>
            <Select
              id="chart-x"
              value={spec.x || ''}
              onChange={(e) => setSpec((s) => ({ ...s, x: e.target.value || null }))}
            >
              {(isHistogram || isScatter ? numericCols : schema).map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name} ({c.dtype})
                </option>
              ))}
            </Select>
          </div>

          {!isHistogram && (
            <div className="space-y-1.5">
              <label htmlFor="chart-y" className="text-xs font-medium text-ink">
                {isScatter ? 'Y-axis (numeric)' : 'Y-axis / Value column'}
              </label>
              <Select
                id="chart-y"
                value={spec.y || ''}
                onChange={(e) =>
                  setSpec((s) => ({
                    ...s,
                    y: e.target.value || null,
                    aggregation: e.target.value ? s.aggregation : 'count',
                  }))
                }
              >
                {!isScatter && <option value="">(Row count)</option>}
                {(isScatter ? numericCols : schema).map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.dtype})
                  </option>
                ))}
              </Select>
            </div>
          )}

          {!isHistogram && !isScatter && (
            <div className="grid grid-cols-2 gap-2.5">
              <div className="space-y-1.5">
                <label htmlFor="chart-agg" className="text-xs font-medium text-ink">
                  Aggregation
                </label>
                <Select
                  id="chart-agg"
                  value={spec.aggregation}
                  onChange={(e) => setSpec((s) => ({ ...s, aggregation: e.target.value as AggregationType }))}
                >
                  <option value="sum">Sum</option>
                  <option value="avg">Average</option>
                  <option value="count">Count</option>
                  <option value="distinct_count">Distinct count</option>
                  <option value="min">Min</option>
                  <option value="max">Max</option>
                  <option value="median">Median</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <label htmlFor="chart-sort" className="text-xs font-medium text-ink">
                  Sort
                </label>
                <Select
                  id="chart-sort"
                  value={spec.sort}
                  onChange={(e) => setSpec((s) => ({ ...s, sort: e.target.value as ChartSpecification['sort'] }))}
                >
                  <option value="value_desc">Value (high → low)</option>
                  <option value="value_asc">Value (low → high)</option>
                  <option value="label_asc">Label (A → Z)</option>
                  <option value="label_desc">Label (Z → A)</option>
                </Select>
              </div>
            </div>
          )}

          {isDateX && !isHistogram && !isScatter && (
            <div className="space-y-1.5">
              <label htmlFor="chart-gran" className="text-xs font-medium text-ink">
                Date grouping
              </label>
              <Select
                id="chart-gran"
                value={spec.date_granularity || 'month'}
                onChange={(e) => setSpec((s) => ({ ...s, date_granularity: e.target.value as DateGranularity }))}
              >
                <option value="day">Day</option>
                <option value="week">Week</option>
                <option value="month">Month</option>
                <option value="quarter">Quarter</option>
                <option value="year">Year</option>
              </Select>
            </div>
          )}

          <div className="grid grid-cols-2 gap-2.5">
            <div className="space-y-1.5">
              <label htmlFor="chart-limit" className="text-xs font-medium text-ink">
                {isHistogram ? 'Bins' : 'Limit / Top N'}
              </label>
              <Input
                id="chart-limit"
                type="number"
                min={isHistogram ? 5 : 1}
                max={isHistogram ? 60 : 200}
                value={isHistogram ? spec.bins : spec.limit}
                onChange={(e) =>
                  setSpec((s) =>
                    isHistogram
                      ? { ...s, bins: Math.max(5, Math.min(60, Number(e.target.value) || 15)) }
                      : { ...s, limit: Math.max(1, Math.min(200, Number(e.target.value) || 12)) },
                  )
                }
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="chart-palette" className="text-xs font-medium text-ink">
                Palette
              </label>
              <Select
                id="chart-palette"
                value={spec.palette}
                onChange={(e) => setSpec((s) => ({ ...s, palette: e.target.value }))}
              >
                <option value="rowhouse">Rowhouse</option>
                <option value="slate">Slate</option>
                <option value="sage">Sage</option>
              </Select>
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={spec.show_legend}
              onChange={(e) => setSpec((s) => ({ ...s, show_legend: e.target.checked }))}
            />
            Show legend
          </label>

          <Button
            variant="primary"
            className="w-full"
            onClick={() => previewMutation.mutate(spec)}
            disabled={previewMutation.isPending}
          >
            {previewMutation.isPending ? 'Updating preview...' : 'Update preview'}
          </Button>
        </Panel>

        {/* Live preview & filters */}
        <div className="space-y-4 min-w-0">
          {previewData ? (
            <ChartRenderer chart={previewData} height={360} showExport />
          ) : (
            <Panel className="p-8">
              <LoadingState label="Rendering chart preview..." />
            </Panel>
          )}

          <Panel className="p-4">
            <FilterBuilder
              columns={schema}
              filters={spec.filters}
              onChange={(filters) => setSpec((s) => ({ ...s, filters }))}
              onApply={() => previewMutation.mutate(spec)}
              compact
            />
          </Panel>
        </div>
      </div>

      {/* Recommendations */}
      {recommendationsQuery.data && recommendationsQuery.data.recommendations.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">Recommended charts</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {recommendationsQuery.data.recommendations.slice(0, 4).map((rec, idx) => (
              <Panel key={idx} className="p-3.5 flex flex-col justify-between">
                <div>
                  <p className="text-[13px] font-semibold text-ink">{rec.title}</p>
                  <p className="mt-1 text-xs text-ink-secondary">{rec.reason}</p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-3 self-start"
                  onClick={() => {
                    setSpec(rec.spec)
                    previewMutation.mutate(rec.spec)
                  }}
                >
                  Load in builder
                </Button>
              </Panel>
            ))}
          </div>
        </div>
      )}

      {/* Saved charts list */}
      {savedQuery.data && savedQuery.data.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">Saved charts ({savedQuery.data.length})</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {savedQuery.data.map((chart) => (
              <Panel key={chart.id} className="p-3.5 flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => setSearchParams({ chartId: chart.id })}
                  className="min-w-0 text-left cursor-pointer"
                >
                  <p className="truncate text-[13px] font-semibold text-ink hover:text-accent">
                    {chart.title}
                  </p>
                  <p className="text-[11px] text-ink-secondary capitalize">
                    {chart.chart_specification.chart_type.replace('_', ' ')}
                  </p>
                </button>
                <div className="flex items-center gap-0.5 shrink-0">
                  <button
                    type="button"
                    title="Export data CSV"
                    onClick={() => void rowhouseApi.exportChartData(chart.id, `${chart.title}.csv`)}
                    className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                  >
                    <Download className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    title="Duplicate chart"
                    onClick={() => duplicateMutation.mutate(chart.id)}
                    className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-muted hover:text-ink"
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    title="Delete chart"
                    onClick={() => deleteMutation.mutate(chart.id)}
                    className="rounded-[4px] p-1.5 text-ink-secondary hover:bg-danger-soft hover:text-danger"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </Panel>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
