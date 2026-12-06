import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './api/client'
import { fixtureGet } from './api/fixtures'
import App from './App'

function serveFixtures(input: RequestInfo | URL): Promise<Response> {
  const path = String(input).replace(/^\/api/, '')
  try {
    return Promise.resolve(Response.json(fixtureGet(path)))
  } catch (error) {
    const status = error instanceof ApiError ? error.status : 500
    return Promise.resolve(Response.json({ detail: 'not found' }, { status }))
  }
}

describe('App', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn(serveFixtures))
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows KPIs, leads, breakdowns and runs from the API', async () => {
    render(<App />)

    expect(await screen.findByText('Nordfrakt AB')).toBeInTheDocument()
    expect(screen.getByText('Hot leads').nextSibling).toHaveTextContent('12')
    expect(screen.getByText('$1.84')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Signals by country' })).toHaveTextContent('Sweden')
    expect(screen.getByText('LLM budget check failed: provider timeout')).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/stats', expect.anything())
  })

  it('expands a lead with masked contacts and a copyable draft', async () => {
    render(<App />)

    fireEvent.click(await screen.findByRole('button', { name: 'Nordfrakt AB' }))

    const detail = await screen.findByText('Why this lead')
    const panel = within(detail.closest('.detail') as HTMLElement)
    expect(panel.getByText(/i\*\*\*@nordfrakt\.example/)).toBeInTheDocument()
    expect(panel.queryByText(/info@nordfrakt\.example/)).not.toBeInTheDocument()
    expect(panel.getByRole('button', { name: 'Copy' })).toBeInTheDocument()
    expect(panel.getByRole('link', { name: 'Fakturahandläggare' })).toHaveAttribute(
      'href',
      expect.stringContaining('arbetsformedlingen.se'),
    )
    expect(screen.getByRole('button', { name: 'Nordfrakt AB' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('shows an error when the API fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response(null, { status: 503 }))),
    )
    render(<App />)

    expect(await screen.findAllByRole('alert')).not.toHaveLength(0)
    expect(screen.getAllByRole('alert')[0]).toHaveTextContent('503')
  })
})
