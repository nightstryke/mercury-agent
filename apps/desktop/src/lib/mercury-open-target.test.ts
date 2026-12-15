import { describe, expect, it } from 'vitest'

import {
  normalizeMercuryOpenString,
  pathFromMercuryDeepLink,
  pathFromOpenDeepLink,
  resolveMercuryOpenPath
} from './mercury-open-target'

describe('normalizeMercuryOpenString', () => {
  it('accepts hash-router paths and strips a leading hash', () => {
    expect(normalizeMercuryOpenString('/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeMercuryOpenString('#/index-network/intent/1')).toBe('/index-network/intent/1')
  })

  it('maps plugin-scoped mercury:// deep links to the same path', () => {
    expect(normalizeMercuryOpenString('mercury://index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeMercuryOpenString('mercury://index-network/intent/1?focus=true')).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('maps mercury://open/… deep links by stripping the open host', () => {
    expect(normalizeMercuryOpenString('mercury://open/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeMercuryOpenString('mercury://open/settings/plugins')).toBe('/settings/plugins')
  })

  it('rejects reserved mercury kinds and unsafe paths', () => {
    expect(normalizeMercuryOpenString('mercury://blueprint/morning-brief')).toBeNull()
    expect(normalizeMercuryOpenString('mercury://plugin/install')).toBeNull()
    expect(normalizeMercuryOpenString('https://example.com/x')).toBeNull()
    expect(normalizeMercuryOpenString('/../etc/passwd')).toBeNull()
    expect(normalizeMercuryOpenString('index-network')).toBeNull()
  })
})

describe('resolveMercuryOpenPath', () => {
  it('merges structured path + params', () => {
    expect(resolveMercuryOpenPath({ path: '/index-network/intent/1', params: { focus: 'true' } })).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('resolves href the same as a bare string', () => {
    expect(resolveMercuryOpenPath({ href: 'mercury://index-network/intent/1' })).toBe('/index-network/intent/1')
  })
})

describe('pathFromMercuryDeepLink', () => {
  it('builds the navigate path from a plugin-scoped deep-link payload', () => {
    expect(pathFromMercuryDeepLink('index-network', 'intent/1')).toBe('/index-network/intent/1')
  })

  it('builds the navigate path from mercury://open/… payloads', () => {
    expect(pathFromOpenDeepLink('index-network/intent/1')).toBe('/index-network/intent/1')
    expect(pathFromMercuryDeepLink('open', 'agent/42')).toBe('/agent/42')
  })

  it('ignores reserved kinds', () => {
    expect(pathFromMercuryDeepLink('blueprint', 'morning-brief')).toBeNull()
    expect(pathFromMercuryDeepLink('plugin', 'install')).toBeNull()
  })
})
