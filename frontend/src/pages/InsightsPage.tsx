import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Lightbulb, RefreshCw, Save, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { rowhouseApi } from '../api/rowhouse'
import { Button } from '../components/ui/Button'
import { EmptyState, ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { ChartSpecification, InsightsResponse } from '../types/api'
import { DatasetLayout } from './DatasetLayout'

export function InsightsPage() {
  return (
    <DatasetLayout>
      {({ dataset, aiConfigured }) => (
        <InsightsContent
          datasetId={dataset.id}
          versionNumber={dataset.active_version_number}
          aiConfigured={aiConfigured}
        />
      )}
    </DatasetLayout>
  )
}

function InsightsContent({
  datasetId,
  versionNumber,
  aiConfigured,
}: {
  datasetId: string
  versionNumber: number
  aiConfigured: boolean
}) {
  const queryClient = useQueryClient()
  const [data, setData] = useState<InsightsResponse | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const insightsMutation = useMutation({
    mutationFn: (refresh: boolean) => rowhouseApi.aiInsights(datasetId, refresh),
    onSuccess: (res) => {
      setData(res)
    },
  })

  const saveChartMutation = useMutation({
    mutationFn: (spec: ChartSpecification) =>
      rowhouseApi.createChart(datasetId, {
        title: spec.title,
        chart_specification: spec,
        show_on_dashboard: true,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['dashboard', datasetId] })
      queryClient.invalidateQueries({ queryKey: ['charts', datasetId] })
      setNotice('Suggested chart saved to dashboard.')
      setTimeout(() => setNotice(null), 3000)
    },
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Insights</h1>
          <p className="mt-1 text-[13px] text-ink-secondary">
            Evidence-backed findings computed from v{versionNumber} statistics and explained with Adaption.
          </p>
        </div>
        <Button
          variant="primary"
          size="sm"
          onClick={() => insightsMutation.mutate(Boolean(data))}
          disabled={insightsMutation.isPending}
        >
          {data ? (
            <RefreshCw className={`h-3.5 w-3.5 ${insightsMutation.isPending ? 'animate-spin' : ''}`} />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          {insightsMutation.isPending
            ? 'Analyzing evidence...'
            : data
              ? 'Refresh insights'
              : 'Generate insights'}
        </Button>
      </div>

      {notice && (
        <p className="rounded-[6px] border border-success/25 bg-success-soft px-3 py-2 text-xs text-success">
          {notice}
        </p>
      )}

      {insightsMutation.isError && (
        <ErrorState
          message={insightsMutation.error instanceof Error ? insightsMutation.error.message : 'Failed to generate insights.'}
        />
      )}

      {insightsMutation.isPending ? (
        <LoadingState label="Calculating statistical evidence and generating grounded insights..." />
      ) : !data ? (
        <EmptyState
          icon={<Lightbulb className="h-5 w-5" />}
          title="Generate dataset insights"
          description={
            aiConfigured
              ? 'Rowhouse computes rankings, monthly trends, missing values, outliers, and correlations first — then Adaption summarizes them without inventing numbers.'
              : 'Adaption is not configured, so Rowhouse will generate deterministic statistical insights directly from the active dataset.'
          }
          action={
            <Button variant="primary" onClick={() => insightsMutation.mutate(false)}>
              <Sparkles className="h-4 w-4" />
              Generate insights
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-secondary">
            <span>
              Source: <strong className="text-ink">{data.source}</strong>
            </span>
            {data.model && (
              <>
                <span>·</span>
                <span className="font-mono">{data.model}</span>
              </>
            )}
            <span>·</span>
            <span>Dataset v{data.dataset_version_number}</span>
            {data.cached && (
              <>
                <span>·</span>
                <span>Cached</span>
              </>
            )}
          </div>
          {data.note && (
            <p className="text-xs text-ink-secondary">{data.note}</p>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {data.insights.map((insight, idx) => (
              <Panel key={idx} className="p-4 flex flex-col justify-between space-y-3">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-[14px] font-semibold text-ink">{insight.title}</h3>
                    <span className="rounded-[4px] border border-border bg-muted px-2 py-0.5 text-[10px] uppercase tracking-wide text-ink-secondary shrink-0">
                      {insight.category}
                    </span>
                  </div>
                  <p className="text-[13px] leading-relaxed text-ink-secondary">
                    {insight.explanation}
                  </p>
                  {insight.evidence && (
                    <p className="rounded-[4px] bg-muted/70 px-2.5 py-1.5 font-mono text-[11px] text-ink">
                      {insight.evidence}
                    </p>
                  )}
                </div>
                {insight.suggested_chart && (
                  <div className="pt-2 border-t border-border flex items-center justify-between gap-2">
                    <span className="truncate text-xs text-ink-secondary">
                      Suggested: {insight.suggested_chart.title}
                    </span>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => saveChartMutation.mutate(insight.suggested_chart!)}
                      disabled={saveChartMutation.isPending}
                    >
                      <Save className="h-3.5 w-3.5" />
                      Save chart
                    </Button>
                  </div>
                )}
              </Panel>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
