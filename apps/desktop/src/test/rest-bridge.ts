import { vi } from 'vitest'

import type { MercuryApiRequest } from '@/global'

/** Install a fake `window.mercuryDesktop.api`, the preload bridge every REST helper sends through. */
export function installRestBridge(answer: (request: MercuryApiRequest) => object) {
  const api = vi.fn(async (request: MercuryApiRequest) => answer(request))

  Object.defineProperty(window, 'mercuryDesktop', { configurable: true, value: { api }, writable: true })

  return api
}
