import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  MessageSquarePlus,
  Save,
  Send,
  ShieldCheck,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import { rowhouseApi } from '../api/rowhouse'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/Dialog'
import { Textarea } from '../components/ui/Field'
import { EmptyState, ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { ComputedChart } from '../types/api'
import { cn, formatNumber, formatRelativeDate } from '../utils/format'
import { DatasetLayout } from './DatasetLayout'

interface LiveMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  columns?: string[]
  rows?: Record<string, unknown>[]
  filteredRows?: number
  totalRows?: number
  chart?: ComputedChart | null
  datasetVersionNumber?: number
  model?: string | null
  isStaleVersion?: boolean
}

export function AskDataPage() {
  return (
    <DatasetLayout>
      {({ dataset, aiConfigured }) => (
        <AskDataContent
          datasetId={dataset.id}
          versionNumber={dataset.active_version_number}
          aiConfigured={aiConfigured}
        />
      )}
    </DatasetLayout>
  )
}

function AskDataContent({
  datasetId,
  versionNumber,
  aiConfigured,
}: {
  datasetId: string
  versionNumber: number
  aiConfigured: boolean
}) {
  const queryClient = useQueryClient()
  const [question, setQuestion] = useState('')
  const [activeConvId, setActiveConvId] = useState<string | null>(null)
  const [messages, setMessages] = useState<LiveMessage[]>([])
  const [error, setError] = useState<string | null>(null)
  const [excludeSensitive, setExcludeSensitive] = useState(true)
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null)
  const [savedNotice, setSavedNotice] = useState<string | null>(null)

  const conversationsQuery = useQuery({
    queryKey: ['conversations', datasetId],
    queryFn: () => rowhouseApi.listConversations(datasetId),
  })

  const suggestionsQuery = useQuery({
    queryKey: ['suggestions', datasetId, versionNumber],
    queryFn: () => rowhouseApi.aiSuggestions(datasetId, false),
  })

  const askMutation = useMutation({
    mutationFn: (q: string) =>
      rowhouseApi.ask(datasetId, {
        question: q,
        conversation_id: activeConvId,
        exclude_sensitive_columns: excludeSensitive,
      }),
    onMutate: (q) => {
      setError(null)
      setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: 'user', content: q }])
    },
    onSuccess: (res) => {
      setActiveConvId(res.conversation_id)
      setMessages((prev) => [
        ...prev,
        {
          id: res.message_id,
          role: 'assistant',
          content: res.answer,
          columns: res.result.columns,
          rows: res.result.rows,
          filteredRows: res.result.filtered_rows,
          totalRows: res.result.total_rows,
          chart: res.chart,
          datasetVersionNumber: res.dataset_version_number,
          model: res.model,
        },
      ])
      setQuestion('')
      queryClient.invalidateQueries({ queryKey: ['conversations', datasetId] })
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : 'Could not answer the question.')
    },
  })

  const openConversation = async (convId: string) => {
    setError(null)
    try {
      const detail = await rowhouseApi.getConversation(convId)
      setActiveConvId(convId)
      const hydrated: LiveMessage[] = detail.messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        columns: m.result_metadata?.columns,
        rows: m.result_metadata?.rows,
        filteredRows: m.result_metadata?.filtered_rows,
        totalRows: m.result_metadata?.total_rows,
        model: m.result_metadata?.model,
        isStaleVersion: m.is_stale_version,
      }))
      setMessages(hydrated)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to open conversation.')
    }
  }

  const deleteConvMutation = useMutation({
    mutationFn: (id: string) => rowhouseApi.deleteConversation(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ['conversations', datasetId] })
      if (activeConvId === id) {
        setActiveConvId(null)
        setMessages([])
      }
      setDeleteTarget(null)
    },
  })

  const saveChartMutation = useMutation({
    mutationFn: (chart: ComputedChart) =>
      rowhouseApi.createChart(datasetId, {
        title: chart.spec.title,
        chart_specification: chart.spec,
        show_on_dashboard: true,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['dashboard', datasetId] })
      queryClient.invalidateQueries({ queryKey: ['charts', datasetId] })
      setSavedNotice('Chart saved to Dashboard.')
      setTimeout(() => setSavedNotice(null), 3000)
    },
  })

  const submitQuestion = (q: string) => {
    const trimmed = q.trim()
    if (!trimmed || askMutation.isPending) return
    askMutation.mutate(trimmed)
  }

  const conversations = conversationsQuery.data || []

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Ask Data</h1>
          <p className="mt-1 text-[13px] text-ink-secondary">
            Adaption translates your question into a validated query plan; Rowhouse calculates every number deterministically.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            setActiveConvId(null)
            setMessages([])
            setError(null)
          }}
        >
          <MessageSquarePlus className="h-3.5 w-3.5" />
          New conversation
        </Button>
      </div>

      {!aiConfigured && (
        <ErrorState
          title="Adaption is not configured"
          message="Add ADAPTION_API_KEY to your backend .env file to ask natural-language questions. Manual Explorer, Profile, Chart Builder, and Cleaning continue to work normally."
        />
      )}

      {savedNotice && (
        <p className="rounded-[6px] border border-success/25 bg-success-soft px-3 py-2 text-xs text-success">
          {savedNotice}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
        {/* Conversation history */}
        <Panel className="p-3 h-fit space-y-2">
          <p className="px-2 text-[11px] font-medium uppercase tracking-wider text-ink-secondary">
            History
          </p>
          {conversations.length === 0 ? (
            <p className="px-2 py-3 text-xs text-ink-secondary">No conversations yet.</p>
          ) : (
            <ul className="space-y-1 max-h-[420px] overflow-y-auto">
              {conversations.map((conv) => (
                <li
                  key={conv.id}
                  className={cn(
                    'flex items-center justify-between gap-1 rounded-[6px] px-2 py-1.5 text-xs transition-colors',
                    activeConvId === conv.id ? 'bg-accent/10 text-accent' : 'hover:bg-muted text-ink',
                  )}
                >
                  <button
                    type="button"
                    onClick={() => void openConversation(conv.id)}
                    className="min-w-0 flex-1 text-left cursor-pointer"
                  >
                    <p className="truncate font-medium">{conv.title}</p>
                    <p className="text-[10px] text-ink-secondary">{formatRelativeDate(conv.updated_at)}</p>
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete conversation ${conv.title}`}
                    onClick={() => setDeleteTarget(conv.id)}
                    className="rounded-[4px] p-1 text-ink-secondary hover:text-danger"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        {/* Main Q&A surface */}
        <div className="space-y-4 min-w-0">
          {messages.length === 0 ? (
            <EmptyState
              title="Ask a question about this dataset"
              description="Ask follow-ups like 'Now show only the last 3 months' or 'Compare by category'. Every metric is computed directly from the active dataset version."
              action={
                <div className="flex flex-wrap justify-center gap-2 max-w-2xl">
                  {(suggestionsQuery.data?.suggestions || []).map((s) => (
                    <button
                      key={s}
                      type="button"
                      disabled={!aiConfigured || askMutation.isPending}
                      onClick={() => submitQuestion(s)}
                      className="rounded-[6px] border border-border bg-surface px-3 py-1.5 text-xs text-ink hover:border-accent hover:text-accent transition-colors cursor-pointer disabled:opacity-50"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              }
            />
          ) : (
            <div className="space-y-4">
              {messages.map((msg) => (
                <Panel
                  key={msg.id}
                  className={cn(
                    'p-4 space-y-3',
                    msg.role === 'user' ? 'bg-muted/60' : 'bg-surface',
                  )}
                >
                  <div className="flex items-center justify-between gap-2 text-[11px] text-ink-secondary">
                    <span className="font-semibold uppercase tracking-wider text-ink">
                      {msg.role === 'user' ? 'You' : 'Rowhouse + Adaption'}
                    </span>
                    <div className="flex items-center gap-2 font-mono">
                      {msg.model && <span>{msg.model}</span>}
                      {msg.datasetVersionNumber && <span>v{msg.datasetVersionNumber}</span>}
                      {msg.isStaleVersion && (
                        <span className="text-warning">older dataset version</span>
                      )}
                    </div>
                  </div>
                  <p className="text-[14px] leading-relaxed text-ink whitespace-pre-wrap">{msg.content}</p>

                  {msg.chart && (
                    <ChartRenderer
                      chart={msg.chart}
                      height={260}
                      showExport
                      headerActions={
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => saveChartMutation.mutate(msg.chart!)}
                          disabled={saveChartMutation.isPending}
                        >
                          <Save className="h-3.5 w-3.5" />
                          Save chart
                        </Button>
                      }
                    />
                  )}

                  {msg.columns && msg.columns.length > 0 && msg.rows && msg.rows.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="overflow-x-auto rounded-[6px] border border-border">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-muted border-b border-border">
                            <tr>
                              {msg.columns.map((c) => (
                                <th key={c} className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                                  {c}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border bg-surface">
                            {msg.rows.slice(0, 15).map((r, rIdx) => (
                              <tr key={rIdx}>
                                {msg.columns!.map((c) => (
                                  <td key={c} className="whitespace-nowrap px-3 py-1.5 text-ink tabular-nums">
                                    {r[c] === null || r[c] === undefined
                                      ? '—'
                                      : typeof r[c] === 'number'
                                        ? formatNumber(Number(r[c]))
                                        : String(r[c])}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {msg.filteredRows !== undefined && msg.totalRows !== undefined && (
                        <p className="text-[11px] text-ink-secondary tabular-nums">
                          Computed across {formatNumber(msg.filteredRows)} of {formatNumber(msg.totalRows)} rows.
                        </p>
                      )}
                    </div>
                  )}
                </Panel>
              ))}
              {askMutation.isPending && (
                <Panel className="p-4">
                  <LoadingState label="Planning query with Adaption and computing results..." className="py-4" />
                </Panel>
              )}
            </div>
          )}

          {error && <ErrorState title="Question error" message={error} />}

          {/* Input composer */}
          <Panel className="p-3 space-y-2.5">
            <form
              onSubmit={(e) => {
                e.preventDefault()
                submitQuestion(question)
              }}
              className="space-y-2.5"
            >
              <Textarea
                aria-label="Ask a question about your dataset"
                placeholder="Ask a question or follow-up (e.g., Which region generated the most revenue?)..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    submitQuestion(question)
                  }
                }}
                rows={2}
                disabled={!aiConfigured || askMutation.isPending}
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="inline-flex items-center gap-1.5 text-[11px] text-ink-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={excludeSensitive}
                    onChange={(e) => setExcludeSensitive(e.target.checked)}
                  />
                  <ShieldCheck className="h-3.5 w-3.5 text-success" />
                  Redact sensitive-looking columns from AI context
                </label>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  disabled={!aiConfigured || !question.trim() || askMutation.isPending}
                >
                  <Send className="h-3.5 w-3.5" />
                  Ask Data
                </Button>
              </div>
            </form>
          </Panel>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && deleteConvMutation.mutate(deleteTarget)}
        title="Delete conversation?"
        description="This permanently removes this conversation and its saved messages."
        confirmLabel="Delete"
        danger
        loading={deleteConvMutation.isPending}
      />
    </div>
  )
}
