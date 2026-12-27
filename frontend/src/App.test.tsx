import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { App } from './App'

describe('Rowhouse App shell', () => {
  it('renders brand identity and welcome empty state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          status: 'ok',
          app: 'Rowhouse',
          database: 'connected',
          ai_configured: false,
        }),
      }),
    )

    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(screen.getByText('Rowhouse')).toBeInTheDocument()
    expect(await screen.findByText('Welcome to Rowhouse')).toBeInTheDocument()
    vi.unstubAllGlobals()
  })
})
