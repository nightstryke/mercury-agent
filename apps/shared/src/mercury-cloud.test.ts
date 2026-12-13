import { describe, expect, it } from 'vitest'

import { isMercuryCloudUrl } from './mercury-cloud'

describe('isMercuryCloudUrl', () => {
  it('recognises production and staging agent hosts, nothing else', () => {
    expect(isMercuryCloudUrl('https://ares-3009.agents.nousresearch.com')).toBe(true)
    expect(isMercuryCloudUrl('https://ares--app.agents.staging-nousresearch.com/')).toBe(true)
    expect(isMercuryCloudUrl('https://agents.nousresearch.com.evil.example')).toBe(false)
    expect(isMercuryCloudUrl('https://my-box.tailnet.ts.net')).toBe(false)
    expect(isMercuryCloudUrl('not a url')).toBe(false)
    expect(isMercuryCloudUrl(undefined)).toBe(false)
  })
})
