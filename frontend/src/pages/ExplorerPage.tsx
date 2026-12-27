import { useQuery } from '@tanstack/react-query'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Columns3,
  Download,
  Search,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { rowhouseApi } from '../api/rowhouse'
import { FilterBuilder } from '../components/data/FilterBuilder'
import { Button } from '../components/ui/Button'
import { Input, Select } from '../components/ui/Field'
import { ErrorState, LoadingState, Panel } from '../components/ui/Surface'
import type { ColumnSchema, FilterCondition, SortSpec } from '../types/api'
import { formatNumber } from '../utils/format'
import { DatasetLayout } from './DatasetLayout'

export function ExplorerPage() {
  return (
    <DatasetLayout>
      {({ dataset }) => (
        <ExplorerContent
          datasetId={dataset.id}
          versionNumber={dataset.active_version_number}
          schema={dataset.columns_schema}
        />
      )}
    </DatasetLayout>
  )
}

function ExplorerContent({
  datasetId,
  versionNumber,
  schema,
}: {
  datasetId: string
  versionNumber: number
  schema: ColumnSchema[]
}) {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(50)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<SortSpec[]>([])
  const [draftFilters, setDraftFilters] = useState<FilterCondition[]>([])
  const [appliedFilters, setAppliedFilters] = useState<FilterCondition[]>([])
  const [hiddenCols, setHiddenCols] = useState<Set<string>>(new Set())
  const [colMenuOpen, setColMenuOpen] = useState(false)
  const [exporting, setExporting] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(searchInput)
      setPage(1)
    }, 280)
    return () => clearTimeout(t)
  }, [searchInput])

  const visibleColumns = schema.map((c) => c.name).filter((name) => !hiddenCols.has(name))

  const rowsQuery = useQuery({
    queryKey: ['rows', datasetId, versionNumber, page, pageSize, search, sort, appliedFilters],
    queryFn: () =>
      rowhouseApi.queryRows(datasetId, {
        page,
        page_size: pageSize,
        search,
        sort,
        filters: appliedFilters,
      }),
  })

  const toggleSort = (column: string) => {
    setPage(1)
    setSort((prev) => {
      const current = prev[0]
      if (!current || current.column !== column) return [{ column, direction: 'asc' }]
      if (current.direction === 'asc') return [{ column, direction: 'desc' }]
      return []
    })
  }

  const handleExport = async () => {
    setExporting(true)
    try {
      await rowhouseApi.exportDataset(datasetId, {
        scope: appliedFilters.length > 0 || search ? 'filtered' : 'current',
        filters: appliedFilters,
        search,
        sort,
        columns: visibleColumns.length > 0 ? visibleColumns : undefined,
      })
    } finally {
      setExporting(false)
    }
  }

  const data = rowsQuery.data

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">Data Explorer</h1>
          <p className="mt-1 text-[13px] text-ink-secondary tabular-nums">
            {data
              ? `${formatNumber(data.filtered_rows)} matching rows of ${formatNumber(data.total_rows)} total (v${versionNumber})`
              : 'Browse, search, sort, and filter rows server-side.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Button variant="secondary" size="sm" onClick={() => setColMenuOpen((o) => !o)}>
              <Columns3 className="h-3.5 w-3.5" />
              Columns ({visibleColumns.length}/{schema.length})
            </Button>
            {colMenuOpen && (
              <div className="absolute right-0 mt-1.5 z-30 w-56 max-h-72 overflow-y-auto rounded-[8px] border border-border bg-surface p-2 shadow-md">
                {schema.map((col) => {
                  const checked = !hiddenCols.has(col.name)
                  return (
                    <label
                      key={col.name}
                      className="flex items-center gap-2 rounded-[4px] px-2 py-1.5 text-xs hover:bg-muted cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => {
                          setHiddenCols((prev) => {
                            const next = new Set(prev)
                            if (checked && visibleColumns.length > 1) next.add(col.name)
                            else next.delete(col.name)
                            return next
                          })
                        }}
                      />
                      <span className="truncate text-ink">{col.name}</span>
                    </label>
                  )
                })}
              </div>
            )}
          </div>
          <Button variant="secondary" size="sm" onClick={() => void handleExport()} disabled={exporting}>
            <Download className="h-3.5 w-3.5" />
            {exporting ? 'Exporting...' : 'Export filtered CSV'}
          </Button>
        </div>
      </div>

      <Panel className="p-4 space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-secondary" />
            <Input
              aria-label="Global search"
              placeholder="Search across all columns..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="pl-9"
            />
          </div>
          <div className="w-36">
            <Select
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value))
                setPage(1)
              }}
            >
              <option value={25}>25 / page</option>
              <option value={50}>50 / page</option>
              <option value={100}>100 / page</option>
              <option value={200}>200 / page</option>
            </Select>
          </div>
        </div>
        <FilterBuilder
          columns={schema}
          filters={draftFilters}
          onChange={(next) => {
            setDraftFilters(next)
            if (next.length === 0 && appliedFilters.length > 0) {
              setAppliedFilters([])
              setPage(1)
            }
          }}
          onApply={() => {
            setAppliedFilters(draftFilters)
            setPage(1)
          }}
          compact
        />
      </Panel>

      {rowsQuery.isLoading ? (
        <LoadingState label="Querying dataset rows..." />
      ) : rowsQuery.isError || !data ? (
        <ErrorState
          message={rowsQuery.error instanceof Error ? rowsQuery.error.message : 'Failed to load rows.'}
          onRetry={() => void rowsQuery.refetch()}
        />
      ) : (
        <Panel className="overflow-hidden">
          <div className="overflow-x-auto max-h-[580px]">
            <table className="w-full text-left text-[13px] border-collapse">
              <thead className="sticky top-0 z-10 bg-muted border-b border-border">
                <tr>
                  <th className="px-3 py-2.5 text-[11px] font-medium text-ink-secondary w-12">#</th>
                  {visibleColumns.map((col) => {
                    const activeSort = sort[0]?.column === col ? sort[0].direction : null
                    return (
                      <th key={col} className="whitespace-nowrap px-3 py-2.5 font-medium text-ink">
                        <button
                          type="button"
                          onClick={() => toggleSort(col)}
                          className="inline-flex items-center gap-1.5 hover:text-accent cursor-pointer"
                        >
                          <span>{col}</span>
                          {activeSort === 'asc' ? (
                            <ArrowUp className="h-3.5 w-3.5 text-accent" />
                          ) : activeSort === 'desc' ? (
                            <ArrowDown className="h-3.5 w-3.5 text-accent" />
                          ) : (
                            <ArrowUpDown className="h-3 w-3 opacity-40" />
                          )}
                        </button>
                      </th>
                    )
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-border bg-surface">
                {data.rows.length === 0 ? (
                  <tr>
                    <td colSpan={visibleColumns.length + 1} className="px-4 py-10 text-center text-ink-secondary">
                      No rows match the current search or filters.
                    </td>
                  </tr>
                ) : (
                  data.rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-muted/40">
                      <td className="px-3 py-2 text-xs font-mono text-ink-secondary tabular-nums">
                        {(data.page - 1) * data.page_size + idx + 1}
                      </td>
                      {visibleColumns.map((col) => {
                        const val = row[col]
                        const isEmpty = val === null || val === undefined || val === ''
                        return (
                          <td
                            key={col}
                            className="whitespace-nowrap px-3 py-2 text-ink tabular-nums max-w-[260px] truncate"
                            title={isEmpty ? '' : String(val)}
                          >
                            {isEmpty ? (
                              <span className="text-xs italic text-ink-secondary/50">empty</span>
                            ) : (
                              String(val)
                            )}
                          </td>
                        )
                      })}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border bg-surface px-4 py-3 text-xs text-ink-secondary">
            <span className="tabular-nums">
              Page <strong className="text-ink">{data.page}</strong> of{' '}
              <strong className="text-ink">{data.total_pages}</strong> ·{' '}
              {formatNumber(data.filtered_rows)} rows
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </Panel>
      )}
    </div>
  )
}
