export type ColumnDtype =
  | 'integer'
  | 'float'
  | 'boolean'
  | 'date'
  | 'datetime'
  | 'categorical'
  | 'text'
  | 'unknown'

export type FilterOperator =
  | 'equals'
  | 'not_equals'
  | 'contains'
  | 'not_contains'
  | 'is_empty'
  | 'is_not_empty'
  | 'gt'
  | 'lt'
  | 'gte'
  | 'lte'
  | 'between'
  | 'before'
  | 'after'
  | 'on'
  | 'is_true'
  | 'is_false'

export type AggregationType =
  | 'count'
  | 'sum'
  | 'avg'
  | 'min'
  | 'max'
  | 'median'
  | 'distinct_count'

export type DateGranularity = 'day' | 'week' | 'month' | 'quarter' | 'year'

export type ChartType =
  | 'bar'
  | 'horizontal_bar'
  | 'line'
  | 'area'
  | 'donut'
  | 'scatter'
  | 'histogram'

export interface FilterCondition {
  column: string
  operator: FilterOperator
  value?: string | number | boolean | null
  value_end?: string | number | null
}

export interface SortSpec {
  column: string
  direction: 'asc' | 'desc'
}

export interface HealthResponse {
  status: string
  app: string
  environment: string
  database: string
  ai_configured: boolean
}

export interface AiStatus {
  configured: boolean
  provider: string
  model: string | null
  message: string
}

export interface Project {
  id: string
  name: string
  description: string
  dataset_count: number
  created_at: string
  updated_at: string
}

export interface ColumnSchema {
  name: string
  dtype: ColumnDtype
  nullable: boolean
  non_null_count: number
  missing_count: number
  unique_count: number
  sample_values: unknown[]
}

export interface Dataset {
  id: string
  project_id: string
  name: string
  original_filename: string
  file_type: string
  selected_sheet: string | null
  active_version_id: string | null
  active_version_number: number
  is_sample: boolean
  row_count: number
  column_count: number
  columns_schema: ColumnSchema[]
  created_at: string
  updated_at: string
}

export interface UploadPreview {
  temp_file_id: string
  original_filename?: string
  file_type: string
  sheets: string[]
  selected_sheet: string | null
  empty_sheet: boolean
  error_message?: string
  row_count: number
  column_count: number
  columns_schema: ColumnSchema[]
  preview_rows: Record<string, unknown>[]
}

export interface RowsQueryResponse {
  columns: string[]
  rows: Record<string, unknown>[]
  page: number
  page_size: number
  total_rows: number
  filtered_rows: number
  total_pages: number
  dataset_version_id: string
  dataset_version_number: number
}

export interface ChartSpecification {
  chart_type: ChartType
  title: string
  x?: string | null
  y?: string | null
  group_by?: string | null
  aggregation: AggregationType
  date_granularity?: DateGranularity | null
  sort: 'none' | 'asc' | 'desc' | 'value_asc' | 'value_desc' | 'label_asc' | 'label_desc'
  limit: number
  bins: number
  filters: FilterCondition[]
  x_label?: string | null
  y_label?: string | null
  palette: string
  show_legend: boolean
}

export interface ComputedChart {
  spec: ChartSpecification
  data: Record<string, unknown>[]
  series: string[]
  x_key: string
  y_key: string
  filtered_rows: number
  dataset_version_id?: string
}

export interface SavedChart {
  id: string
  project_id: string
  dataset_id: string
  dataset_version_id: string | null
  title: string
  chart_specification: ChartSpecification
  dashboard_position: number
  show_on_dashboard: boolean
  created_at: string
  updated_at: string
  computed?: ComputedChart
}

export interface DashboardKpi {
  id: string
  label: string
  value: number
  format: 'integer' | 'decimal' | 'percent'
  subtitle?: string
  column?: string
}

export interface DashboardResponse {
  kpis: DashboardKpi[]
  auto_charts: { id: string; reason: string; chart: ComputedChart }[]
  saved_charts: {
    id: string
    title: string
    chart_specification: ChartSpecification
    dashboard_position: number
    computed?: ComputedChart
    error?: string
  }[]
  configuration: {
    chart_order?: string[]
    hidden_auto_charts?: string[]
    default_filters?: FilterCondition[]
  }
  total_rows: number
  filtered_rows: number
  date_columns: string[]
  dataset_version_id: string
  dataset_version_number: number
}

export interface ColumnProfile {
  name: string
  dtype: ColumnDtype
  non_null_count: number
  missing_count: number
  missing_percentage: number
  unique_count: number
  most_frequent_values: { value: string; count: number }[]
  numeric?: {
    min: number
    max: number
    mean: number
    median: number
    std: number
    q1: number
    q3: number
    iqr: number
    zero_count: number
    negative_count: number
    outlier_count: number
    outlier_lower_bound: number
    outlier_upper_bound: number
    outlier_method: string
    histogram: { bin: string; start: number; end: number; count: number }[]
  }
  categorical?: {
    most_frequent: string
    most_frequent_count: number
    cardinality: number
    top_categories: { value: string; count: number; percentage: number }[]
  }
  date?: {
    earliest_date: string
    latest_date: string
    date_range_days: number
    invalid_or_missing_count: number
    distribution: { period: string; count: number }[]
  }
  text?: {
    min_length: number
    max_length: number
    avg_length: number
    common_values: { value: string; count: number }[]
  }
}

export interface DatasetProfile {
  summary: {
    total_rows: number
    total_columns: number
    numeric_columns: number
    categorical_columns: number
    date_columns: number
    text_columns: number
    boolean_columns: number
    unknown_columns: number
    missing_value_count: number
    missing_value_percentage: number
    duplicate_row_count: number
    duplicate_percentage: number
    total_outlier_count: number
    memory_bytes: number
    quality_score: number
    quality_label: string
  }
  columns: ColumnProfile[]
  correlations: {
    columns: string[]
    matrix: (number | null)[][]
    pairs: { col_a: string; col_b: string; correlation: number; abs_correlation: number }[]
    note: string
  }
  dataset_version_id: string
  dataset_version_number: number
}

export interface DatasetVersion {
  id: string
  dataset_id: string
  parent_version_id: string | null
  version_number: number
  operation_type: string
  operation_label: string
  operation_parameters: Record<string, unknown>
  row_count: number
  column_count: number
  is_active: boolean
  created_at: string
}

export interface CleaningPreview {
  operation: string
  operation_label: string
  affected_rows: number
  summary: string
  changed_columns: string[]
  before: { row_count: number; column_count: number; missing_count: number }
  after: { row_count: number; column_count: number; missing_count: number }
  preview_columns: string[]
  preview_rows: Record<string, unknown>[]
}

export interface CleaningHistoryItem {
  id: string
  operation_type: string
  operation_label: string
  parameters: Record<string, unknown>
  affected_rows: number
  summary: string
  created_at: string
}

export interface AskResponse {
  conversation_id: string
  conversation_title: string
  message_id: string
  answer: string
  plan: Record<string, unknown>
  result: {
    columns: string[]
    rows: Record<string, unknown>[]
    filtered_rows: number
    total_rows: number
    needs_clarification?: boolean
    unsupported?: boolean
  }
  chart: ComputedChart | null
  dataset_version_id: string
  dataset_version_number: number
  model: string | null
  redacted_columns: string[]
}

export interface ConversationSummary {
  id: string
  project_id: string
  dataset_id: string
  title: string
  message_count: number
  created_at: string
  updated_at: string
}

export interface ConversationDetail {
  id: string
  project_id: string
  dataset_id: string
  title: string
  active_version_id: string | null
  messages: {
    id: string
    role: 'user' | 'assistant'
    content: string
    query_plan: Record<string, unknown> | null
    result_metadata: {
      columns?: string[]
      rows?: Record<string, unknown>[]
      filtered_rows?: number
      total_rows?: number
      filters?: FilterCondition[]
      operation?: string
      model?: string | null
    } | null
    chart_specification: ChartSpecification | null
    dataset_version_id: string | null
    is_stale_version: boolean
    created_at: string
  }[]
}

export interface InsightItem {
  title: string
  explanation: string
  category: string
  relevant_columns: string[]
  evidence: string
  suggested_chart: ChartSpecification | null
}

export interface InsightsResponse {
  insights: InsightItem[]
  evidence_summary: DatasetProfile['summary']
  source: string
  model: string | null
  cached: boolean
  note?: string | null
  dataset_version_number: number
}

export interface ChartRecommendation {
  title: string
  reason: string
  spec: ChartSpecification
}
