import type {
  AiStatus,
  AskResponse,
  ChartRecommendation,
  ChartSpecification,
  CleaningHistoryItem,
  CleaningPreview,
  ComputedChart,
  ConversationDetail,
  ConversationSummary,
  DashboardResponse,
  Dataset,
  DatasetProfile,
  DatasetVersion,
  FilterCondition,
  HealthResponse,
  InsightsResponse,
  Project,
  RowsQueryResponse,
  SavedChart,
  SortSpec,
  UploadPreview,
} from '../types/api'
import { apiDownload, apiRequest, triggerBrowserDownload } from './client'

export const rowhouseApi = {
  health: () => apiRequest<HealthResponse>('/health'),
  aiStatus: () => apiRequest<AiStatus>('/ai/status'),

  // Projects
  listProjects: (params: { search?: string; sort?: string; order?: string } = {}) => {
    const qs = new URLSearchParams()
    if (params.search) qs.set('search', params.search)
    if (params.sort) qs.set('sort', params.sort)
    if (params.order) qs.set('order', params.order)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest<Project[]>(`/projects${suffix}`)
  },
  getProject: (projectId: string) => apiRequest<Project>(`/projects/${projectId}`),
  createProject: (body: { name: string; description?: string }) =>
    apiRequest<Project>('/projects', { method: 'POST', body: JSON.stringify(body) }),
  updateProject: (projectId: string, body: { name?: string; description?: string }) =>
    apiRequest<Project>(`/projects/${projectId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteProject: (projectId: string) =>
    apiRequest<void>(`/projects/${projectId}`, { method: 'DELETE' }),
  createSampleProject: () =>
    apiRequest<{ project: Project; dataset: Dataset }>('/projects/sample', { method: 'POST' }),

  // Datasets
  listDatasets: (projectId: string) => apiRequest<Dataset[]>(`/projects/${projectId}/datasets`),
  getDataset: (datasetId: string) => apiRequest<Dataset>(`/datasets/${datasetId}`),
  renameDataset: (datasetId: string, name: string) =>
    apiRequest<Dataset>(`/datasets/${datasetId}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  deleteDataset: (datasetId: string) =>
    apiRequest<void>(`/datasets/${datasetId}`, { method: 'DELETE' }),
  previewUpload: (file: File, selectedSheet?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (selectedSheet) form.append('selected_sheet', selectedSheet)
    return apiRequest<UploadPreview>('/datasets/preview', { method: 'POST', body: form })
  },
  previewExcelSheet: (tempFileId: string, selectedSheet: string) =>
    apiRequest<UploadPreview>(
      `/datasets/excel/preview-sheet?temp_file_id=${encodeURIComponent(tempFileId)}&selected_sheet=${encodeURIComponent(selectedSheet)}`,
      { method: 'POST' },
    ),
  importDataset: (body: {
    project_id: string
    temp_file_id: string
    name: string
    selected_sheet?: string | null
  }) => apiRequest<Dataset>('/datasets/import', { method: 'POST', body: JSON.stringify(body) }),
  downloadSample: async () => {
    const { blob, filename } = await apiDownload('/samples/retail_sales', {}, 'retail_sales.csv')
    triggerBrowserDownload(blob, filename)
  },

  // Explorer & Analytics
  queryRows: (
    datasetId: string,
    body: {
      page: number
      page_size: number
      search?: string
      sort?: SortSpec[]
      filters?: FilterCondition[]
      columns?: string[]
    },
  ) =>
    apiRequest<RowsQueryResponse>(`/datasets/${datasetId}/rows/query`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  getProfile: (datasetId: string) => apiRequest<DatasetProfile>(`/datasets/${datasetId}/profile`),
  refreshProfile: (datasetId: string) =>
    apiRequest<DatasetProfile>(`/datasets/${datasetId}/profile/refresh`, { method: 'POST' }),
  getDashboard: (datasetId: string) => apiRequest<DashboardResponse>(`/datasets/${datasetId}/dashboard`),
  generateDashboard: (datasetId: string, filters: FilterCondition[]) =>
    apiRequest<DashboardResponse>(`/datasets/${datasetId}/dashboard/generate`, {
      method: 'POST',
      body: JSON.stringify(filters),
    }),
  updateDashboardConfig: (
    datasetId: string,
    body: { chart_order?: string[]; hidden_auto_charts?: string[]; default_filters?: FilterCondition[] },
  ) =>
    apiRequest<DashboardResponse['configuration']>(`/datasets/${datasetId}/dashboard`, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),

  // Charts
  previewChart: (datasetId: string, spec: ChartSpecification) =>
    apiRequest<ComputedChart>(`/datasets/${datasetId}/charts/preview`, {
      method: 'POST',
      body: JSON.stringify(spec),
    }),
  listCharts: (datasetId: string) => apiRequest<SavedChart[]>(`/datasets/${datasetId}/charts`),
  getChart: (chartId: string) => apiRequest<SavedChart>(`/charts/${chartId}`),
  createChart: (
    datasetId: string,
    body: { title: string; chart_specification: ChartSpecification; show_on_dashboard?: boolean },
  ) =>
    apiRequest<SavedChart>(`/datasets/${datasetId}/charts`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateChart: (
    chartId: string,
    body: {
      title?: string
      chart_specification?: ChartSpecification
      dashboard_position?: number
      show_on_dashboard?: boolean
    },
  ) =>
    apiRequest<SavedChart>(`/charts/${chartId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  duplicateChart: (chartId: string) =>
    apiRequest<SavedChart>(`/charts/${chartId}/duplicate`, { method: 'POST' }),
  deleteChart: (chartId: string) => apiRequest<void>(`/charts/${chartId}`, { method: 'DELETE' }),
  exportChartData: async (chartId: string, fallback = 'chart_data.csv') => {
    const { blob, filename } = await apiDownload(`/charts/${chartId}/export/data`, {}, fallback)
    triggerBrowserDownload(blob, filename)
  },

  // Cleaning & Versions
  cleaningOperations: () => apiRequest<{ id: string; label: string }[]>('/cleaning/operations'),
  previewCleaning: (
    datasetId: string,
    body: { operation: string; columns: string[]; parameters: Record<string, unknown>; filters?: FilterCondition[] },
  ) =>
    apiRequest<CleaningPreview>(`/datasets/${datasetId}/clean/preview`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  applyCleaning: (
    datasetId: string,
    body: { operation: string; columns: string[]; parameters: Record<string, unknown>; filters?: FilterCondition[] },
  ) =>
    apiRequest<{ dataset: Dataset; version: DatasetVersion; summary: CleaningPreview }>(
      `/datasets/${datasetId}/clean/apply`,
      { method: 'POST', body: JSON.stringify(body) },
    ),
  cleaningHistory: (datasetId: string) =>
    apiRequest<CleaningHistoryItem[]>(`/datasets/${datasetId}/clean/history`),
  listVersions: (datasetId: string) =>
    apiRequest<DatasetVersion[]>(`/datasets/${datasetId}/versions`),
  restoreVersion: (datasetId: string, versionId: string) =>
    apiRequest<{ dataset: Dataset; version: DatasetVersion }>(
      `/datasets/${datasetId}/versions/${versionId}/restore`,
      { method: 'POST' },
    ),
  undoCleaning: (datasetId: string) =>
    apiRequest<{ dataset: Dataset; version: DatasetVersion }>(`/datasets/${datasetId}/undo`, {
      method: 'POST',
    }),
  resetDataset: (datasetId: string) =>
    apiRequest<{ dataset: Dataset; version: DatasetVersion }>(`/datasets/${datasetId}/reset`, {
      method: 'POST',
    }),

  // AI
  ask: (
    datasetId: string,
    body: { question: string; conversation_id?: string | null; exclude_sensitive_columns?: boolean },
  ) =>
    apiRequest<AskResponse>(`/datasets/${datasetId}/ask`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  aiChart: (datasetId: string, prompt: string, filters: FilterCondition[] = []) =>
    apiRequest<{ spec: ChartSpecification; chart: ComputedChart; model: string | null }>(
      `/datasets/${datasetId}/ai/chart`,
      { method: 'POST', body: JSON.stringify({ prompt, filters }) },
    ),
  aiInsights: (datasetId: string, refresh = false) =>
    apiRequest<InsightsResponse>(`/datasets/${datasetId}/ai/insights?refresh=${refresh}`, {
      method: 'POST',
    }),
  aiRecommendations: (datasetId: string, useAi = true) =>
    apiRequest<{ recommendations: ChartRecommendation[]; source: string; model: string | null }>(
      `/datasets/${datasetId}/ai/recommendations?use_ai=${useAi}`,
      { method: 'POST' },
    ),
  aiSuggestions: (datasetId: string, useAi = false) =>
    apiRequest<{ suggestions: string[]; source: string; model: string | null }>(
      `/datasets/${datasetId}/ai/suggestions?use_ai=${useAi}`,
      { method: 'POST' },
    ),
  listConversations: (datasetId: string) =>
    apiRequest<ConversationSummary[]>(`/datasets/${datasetId}/conversations`),
  getConversation: (conversationId: string) =>
    apiRequest<ConversationDetail>(`/conversations/${conversationId}`),
  deleteConversation: (conversationId: string) =>
    apiRequest<void>(`/conversations/${conversationId}`, { method: 'DELETE' }),

  // Exports
  exportDataset: async (
    datasetId: string,
    body: {
      scope: 'current' | 'original' | 'filtered' | 'version' | 'profile'
      version_id?: string
      filters?: FilterCondition[]
      search?: string
      sort?: SortSpec[]
      columns?: string[]
    },
    fallback = 'dataset.csv',
  ) => {
    const { blob, filename } = await apiDownload(
      `/datasets/${datasetId}/export`,
      { method: 'POST', body: JSON.stringify(body) },
      fallback,
    )
    triggerBrowserDownload(blob, filename)
  },
}
