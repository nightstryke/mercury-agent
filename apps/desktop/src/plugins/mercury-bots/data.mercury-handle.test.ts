/**
 * @mercury belongs to the default bot only while its source has no real
 * (pre-reservation) `mercury` profile. With one, the roster shows exactly one
 * @mercury — the real profile — and the default answers to @default, so a
 * typed @mercury reaches the same profile the backend's message_agent does.
 */

import { describe, expect, it, vi } from 'vitest'

import { botHandle, botMentionTag, claimDefaultHandles, mergeMultiSourceRoster, resolveRosterMentions } from './data'
import { previewKind } from './row-helpers'
import type { RosterRow } from './types'

vi.mock('@mercury/plugin-sdk', async () => {
  const { atom } = await import('nanostores')

  return { atom, host: {}, queryClient: undefined, useQuery: vi.fn(), useValue: vi.fn() }
})

vi.mock('./shared', () => ({ getPluginCtx: () => null, ID: 'mercury-bots' }))

function roster(names: string[]): RosterRow[] {
  const local = { profiles: names.map(name => ({ name })) }

  // What Electron's buildAgentRoster reports for a single local source: bare-name handles.
  const union = {
    agents: names.map(profile => ({
      connectionId: 'local',
      connectionKind: 'local' as const,
      connectionLabel: 'This device',
      handle: profile,
      profile,
      targetProfile: profile
    })),
    primaryConnectionId: 'local'
  }

  return mergeMultiSourceRoster(local, union, 'local').profiles as RosterRow[]
}

describe('the @mercury handle', () => {
  it.each([
    [['default', 'researcher'], 'default'],
    [['default', 'mercury', 'researcher'], 'mercury']
  ])('roster %j shows one @mercury and a typed @mercury reaches %s', (names, owner) => {
    const rows = roster(names)
    const handles = rows.map(row => botHandle(row.name, row))

    expect(handles.filter(handle => handle === 'mercury')).toHaveLength(1)
    expect(rows.map(row => botMentionTag(row)).filter(tag => tag === 'mercury')).toHaveLength(1)
    expect(resolveRosterMentions('@mercury ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual([owner])
  })

  it('names the default @default once a real mercury profile holds the handle', () => {
    const rows = roster(['default', 'mercury', 'researcher'])
    const byName = Object.fromEntries(rows.map(row => [row.name, botHandle(row.name, row)]))

    expect(byName).toEqual({ default: 'default', mercury: 'mercury', researcher: 'researcher' })
    expect(resolveRosterMentions('@default ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual(['default'])
  })

  it('keeps each source separate: a remote mercury profile does not rename the local default', () => {
    const rows = claimDefaultHandles<Partial<RosterRow>>([
      { connectionId: 'local', name: 'default' },
      { connectionId: 'mini', name: 'default' },
      { connectionId: 'mini', name: 'mercury' }
    ])

    expect(rows.map(row => botHandle(String(row.name), row))).toEqual(['mercury', 'default', 'mercury'])
  })

  it("never lets a source's stale 'mercury' handle on its default answer @mercury", () => {
    // An older backend labels its default @mercury even beside a real mercury profile.
    const rows = claimDefaultHandles<RosterRow>([
      { connectionId: 'mini', handle: 'mercury', name: 'default', remoteSource: true },
      { connectionId: 'mini', handle: 'mercury', name: 'mercury', remoteSource: true },
      { connectionId: 'local', name: 'researcher' }
    ])

    expect(resolveRosterMentions('@mercury ping', rows, { name: 'researcher' }).map(row => row.name)).toEqual(['mercury'])
  })

  it('names a DM sender in a row preview by its roster handle', () => {
    const rows = claimDefaultHandles<RosterRow>(
      ['default', 'mercury', 'researcher'].map(name => ({ connectionId: 'local', name }))
    )

    const sender = (name: string, list: RosterRow[]) =>
      previewKind(`Message from 🤖 ${name} (@x): hi`, list, 'local').fromBot

    expect([sender('default', rows), sender('mercury', rows)]).toEqual(['default', 'mercury'])
    // No real mercury profile: the default is still @mercury (#89484).
    expect(sender('default', claimDefaultHandles<RosterRow>([{ connectionId: 'local', name: 'default' }]))).toBe(
      'mercury'
    )
  })
})
