import { QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, it } from 'vitest'

import type { MercuryApiRequest } from '@/global'
import { queryClient } from '@/lib/query-client'
import type { ToolsetInfo } from '@/types/mercury'

import { AgentToolsets } from './agent-toolsets'

const toolset: ToolsetInfo = {
  name: 'web',
  label: 'Web Search',
  description: 'Search the web and read pages',
  enabled: true,
  configured: true,
  tools: ['web_search', 'web_extract']
}

beforeEach(() => {
  queryClient.clear()
  window.mercuryDesktop = {
    ...window.mercuryDesktop,
    // The toolset's own settings panel loads its provider matrix; an empty one is enough here.
    api: async (_request: MercuryApiRequest) => ({})
  } as typeof window.mercuryDesktop
})

afterEach(cleanup)

it('an expanded toolset row shows its name, description and each tool once', async () => {
  render(
    <MemoryRouter>
      <QueryClientProvider client={queryClient}>
        <AgentToolsets onQueryChange={() => {}} profile="work" query="" toolsets={[toolset]} />
      </QueryClientProvider>
    </MemoryRouter>
  )

  fireEvent.click(screen.getByRole('button', { expanded: false, name: /^Web Search:/ }))
  await screen.findByRole('button', { expanded: true, name: /^Web Search:/ })

  for (const text of ['Web Search', 'Search the web and read pages', 'web_search', 'web_extract']) {
    expect(screen.getAllByText(text)).toHaveLength(1)
  }
})
