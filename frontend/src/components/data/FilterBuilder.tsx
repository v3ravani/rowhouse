import { Plus, RotateCcw, Trash2 } from 'lucide-react'
import type { ColumnSchema, FilterCondition, FilterOperator } from '../../types/api'
import { Button } from '../ui/Button'
import { Input, Select } from '../ui/Field'

const OPERATORS_BY_TYPE: Record<string, { value: FilterOperator; label: string }[]> = {
  numeric: [
    { value: 'equals', label: 'Equals' },
    { value: 'not_equals', label: 'Not equals' },
    { value: 'gt', label: 'Greater than' },
    { value: 'gte', label: 'Greater or equal' },
    { value: 'lt', label: 'Less than' },
    { value: 'lte', label: 'Less or equal' },
    { value: 'between', label: 'Between' },
    { value: 'is_empty', label: 'Is empty' },
    { value: 'is_not_empty', label: 'Is not empty' },
  ],
  date: [
    { value: 'on', label: 'On' },
    { value: 'before', label: 'Before' },
    { value: 'after', label: 'After' },
    { value: 'is_empty', label: 'Is empty' },
    { value: 'is_not_empty', label: 'Is not empty' },
  ],
  boolean: [
    { value: 'is_true', label: 'Is true' },
    { value: 'is_false', label: 'Is false' },
    { value: 'is_empty', label: 'Is empty' },
  ],
  text: [
    { value: 'equals', label: 'Equals' },
    { value: 'not_equals', label: 'Not equals' },
    { value: 'contains', label: 'Contains' },
    { value: 'not_contains', label: 'Does not contain' },
    { value: 'is_empty', label: 'Is empty' },
    { value: 'is_not_empty', label: 'Is not empty' },
  ],
}

function getOperatorGroup(dtype: string) {
  if (dtype === 'integer' || dtype === 'float') return OPERATORS_BY_TYPE.numeric
  if (dtype === 'date' || dtype === 'datetime') return OPERATORS_BY_TYPE.date
  if (dtype === 'boolean') return OPERATORS_BY_TYPE.boolean
  return OPERATORS_BY_TYPE.text
}

const NO_VALUE_OPS = new Set<FilterOperator>(['is_empty', 'is_not_empty', 'is_true', 'is_false'])

interface FilterBuilderProps {
  columns: ColumnSchema[]
  filters: FilterCondition[]
  onChange: (filters: FilterCondition[]) => void
  onApply?: () => void
  compact?: boolean
}

export function FilterBuilder({ columns, filters, onChange, onApply, compact = false }: FilterBuilderProps) {
  const schemaMap = new Map(columns.map((c) => [c.name, c]))

  const addFilter = () => {
    if (columns.length === 0) return
    const first = columns[0]
    const ops = getOperatorGroup(first.dtype)
    onChange([...filters, { column: first.name, operator: ops[0].value, value: '' }])
  }

  const updateFilter = (index: number, patch: Partial<FilterCondition>) => {
    const next = filters.map((item, idx) => {
      if (idx !== index) return item
      if (patch.column && patch.column !== item.column) {
        const col = schemaMap.get(patch.column)
        const ops = getOperatorGroup(col?.dtype || 'text')
        return { column: patch.column, operator: ops[0].value, value: '', value_end: undefined }
      }
      return { ...item, ...patch }
    })
    onChange(next)
  }

  const removeFilter = (index: number) => {
    onChange(filters.filter((_, idx) => idx !== index))
  }

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-ink-secondary">
            Filters {filters.length > 0 ? `(${filters.length})` : ''}
          </span>
          {filters.length > 0 && (
            <span className="text-[11px] text-ink-secondary">Combined with AND</span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <Button variant="secondary" size="sm" onClick={addFilter}>
            <Plus className="h-3.5 w-3.5" />
            Add filter
          </Button>
          {filters.length > 0 && (
            <Button variant="ghost" size="sm" onClick={() => onChange([])}>
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </Button>
          )}
          {onApply && (
            <Button variant="primary" size="sm" onClick={onApply}>
              Apply
            </Button>
          )}
        </div>
      </div>

      {filters.length > 0 && (
        <div className="space-y-2">
          {filters.map((cond, idx) => {
            const colMeta = schemaMap.get(cond.column)
            const dtype = colMeta?.dtype || 'text'
            const ops = getOperatorGroup(dtype)
            const needsValue = !NO_VALUE_OPS.has(cond.operator)
            const isDate = dtype === 'date' || dtype === 'datetime'
            const isNum = dtype === 'integer' || dtype === 'float'

            return (
              <div
                key={`${idx}-${cond.column}`}
                className={`grid gap-2 rounded-[6px] border border-border bg-muted/60 p-2 ${
                  compact ? 'grid-cols-1 sm:grid-cols-[1fr_1fr_1fr_auto]' : 'grid-cols-1 md:grid-cols-[180px_160px_1fr_auto]'
                }`}
              >
                <Select
                  aria-label={`Filter column ${idx + 1}`}
                  value={cond.column}
                  onChange={(e) => updateFilter(idx, { column: e.target.value })}
                >
                  {columns.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </Select>
                <Select
                  aria-label={`Filter operator ${idx + 1}`}
                  value={cond.operator}
                  onChange={(e) => updateFilter(idx, { operator: e.target.value as FilterOperator })}
                >
                  {ops.map((op) => (
                    <option key={op.value} value={op.value}>
                      {op.label}
                    </option>
                  ))}
                </Select>
                <div className="flex items-center gap-2">
                  {needsValue && (
                    <Input
                      aria-label={`Filter value ${idx + 1}`}
                      type={isDate ? 'date' : isNum ? 'number' : 'text'}
                      step={isNum ? 'any' : undefined}
                      placeholder="Value"
                      value={cond.value === null || cond.value === undefined ? '' : String(cond.value)}
                      onChange={(e) => updateFilter(idx, { value: e.target.value })}
                    />
                  )}
                  {needsValue && cond.operator === 'between' && (
                    <Input
                      aria-label={`Filter end value ${idx + 1}`}
                      type="number"
                      step="any"
                      placeholder="Max"
                      value={cond.value_end === null || cond.value_end === undefined ? '' : String(cond.value_end)}
                      onChange={(e) => updateFilter(idx, { value_end: e.target.value })}
                    />
                  )}
                  {!needsValue && (
                    <span className="text-xs text-ink-secondary px-1">No value required</span>
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove filter ${idx + 1}`}
                  onClick={() => removeFilter(idx)}
                  className="text-ink-secondary hover:text-danger"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
