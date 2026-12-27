import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { FilterBuilder } from './components/data/FilterBuilder'
import type { ColumnSchema, FilterCondition } from './types/api'

function mockFetchRoutes(handlers: (url: string, init?: RequestInit) => unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === 'string' ? input : input.toString()
      const data = handlers(url, init)
      return {
        ok: true,
        status: 200,
        headers: new Headers({ 'Content-Type': 'application/json' }),
        json: async () => data,
      }
    }),
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.sessionStorage.clear()
})

describe('WelcomeModal', () => {
  it('displays once per session and dismisses via Enter Workspace button', async () => {
    mockFetchRoutes((url) => {
      if (url.includes('/ai/status')) return { configured: true, provider: 'adaption', model: 'qwen4-35b-a3b', message: 'ok' }
      if (url.includes('/projects')) return []
      return {}
    })

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const { unmount } = render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByText('From raw data to clear decisions.')).toBeInTheDocument()
    expect(screen.getByAltText('Adaption')).toBeInTheDocument()
    expect(screen.getByText(/powered by/i)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /enter workspace/i }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(window.sessionStorage.getItem('rowhouse_welcome_seen')).toBe('1')

    unmount()

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('dismisses via Escape key', async () => {
    mockFetchRoutes((url) => {
      if (url.includes('/ai/status')) return { configured: true, provider: 'adaption', model: 'qwen4-35b-a3b', message: 'ok' }
      if (url.includes('/projects')) return []
      return {}
    })

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('Rowhouse ProjectsPage', () => {
  it('renders brand identity, empty state, and opens create project dialog', async () => {
    window.sessionStorage.setItem('rowhouse_welcome_seen', '1')
    mockFetchRoutes((url) => {
      if (url.includes('/ai/status')) return { configured: true, provider: 'adaption', model: 'qwen4-35b-a3b', message: 'ok' }
      if (url.includes('/projects')) return []
      return {}
    })

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(screen.getByText('Rowhouse')).toBeInTheDocument()
    expect(await screen.findByText('Your data, in perspective.')).toBeInTheDocument()
    expect(await screen.findByText('Adaption connected')).toBeInTheDocument()
    const ghLink = screen.getByRole('link', { name: /view rowhouse on github/i })
    expect(ghLink).toHaveAttribute('href', 'https://github.com/v3ravani/rowhouse')
    expect(ghLink).toHaveAttribute('target', '_blank')

    await userEvent.click(screen.getByRole('button', { name: /new project/i }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.getByLabelText(/project name/i)).toBeInTheDocument()
  })

  it('lists existing projects returned by the API', async () => {
    window.sessionStorage.setItem('rowhouse_welcome_seen', '1')
    mockFetchRoutes((url) => {
      if (url.includes('/ai/status')) return { configured: false, provider: 'adaption', model: null, message: 'not configured' }
      if (url.includes('/projects')) {
        return [
          {
            id: 'p-1',
            name: 'Retail Q4 Analysis',
            description: 'Regional revenue breakdown',
            dataset_count: 2,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        ]
      }
      return {}
    })

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(await screen.findByText('Retail Q4 Analysis')).toBeInTheDocument()
    expect(screen.getByText(/2 datasets/i)).toBeInTheDocument()
    expect(await screen.findByText('Adaption not configured')).toBeInTheDocument()
  })
})

describe('FilterBuilder', () => {
  it('adds and removes typed filter conditions', async () => {
    const columns: ColumnSchema[] = [
      { name: 'region', dtype: 'categorical', nullable: false, non_null_count: 10, missing_count: 0, unique_count: 4, sample_values: ['West'] },
      { name: 'revenue', dtype: 'float', nullable: false, non_null_count: 10, missing_count: 0, unique_count: 10, sample_values: [100] },
    ]
    let current: FilterCondition[] = []
    const onChange = vi.fn((next: FilterCondition[]) => {
      current = next
    })

    const { rerender } = render(<FilterBuilder columns={columns} filters={current} onChange={onChange} />)
    await userEvent.click(screen.getByRole('button', { name: /add filter/i }))
    expect(onChange).toHaveBeenCalledTimes(1)
    expect(current[0].column).toBe('region')

    rerender(<FilterBuilder columns={columns} filters={current} onChange={onChange} />)
    expect(screen.getByLabelText(/filter column 1/i)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /remove filter 1/i }))
    expect(current).toHaveLength(0)
  })
})

describe('AskDataPage unavailable state', () => {
  it('shows clear message when Adaption is not configured', async () => {
    mockFetchRoutes((url) => {
      if (url.includes('/ai/status')) return { configured: false, provider: 'adaption', model: null, message: 'missing key' }
      if (url.includes('/datasets/ds-1/conversations')) return []
      if (url.includes('/datasets/ds-1/ai/suggestions')) return { suggestions: ['Which region leads revenue?'], source: 'deterministic_baseline', model: null }
      if (url.includes('/datasets/ds-1')) {
        return {
          id: 'ds-1',
          project_id: 'p-1',
          name: 'Retail Sales',
          original_filename: 'retail_sales.csv',
          file_type: 'csv',
          selected_sheet: null,
          active_version_id: 'v-1',
          active_version_number: 1,
          is_sample: true,
          row_count: 100,
          column_count: 2,
          columns_schema: [],
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        }
      }
      if (url.includes('/projects/p-1')) {
        return {
          id: 'p-1',
          name: 'Sample',
          description: '',
          dataset_count: 1,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        }
      }
      return {}
    })

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/datasets/ds-1/ask']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(await screen.findByText('Adaption is not configured')).toBeInTheDocument()
  })
})
