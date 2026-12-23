import { describe, expect, it } from 'vitest'
import { applyEvent, emptyDraft } from './draft'

describe('applyEvent', () => {
  it('accumulates content deltas', () => {
    let d = emptyDraft()
    d = applyEvent(d, { event: 'content', delta: '你' })
    d = applyEvent(d, { event: 'content', delta: '好' })
    expect(d.content).toBe('你好')
  })

  it('accumulates reasoning separately from content', () => {
    let d = emptyDraft()
    d = applyEvent(d, { event: 'reasoning', delta: '先想' })
    d = applyEvent(d, { event: 'content', delta: '答' })
    expect(d.reasoning).toBe('先想')
    expect(d.content).toBe('答')
  })

  it('sets searching status then sources', () => {
    let d = emptyDraft()
    d = applyEvent(d, { event: 'search', status: 'searching' })
    expect(d.searching).toBe(true)
    d = applyEvent(d, { event: 'search', sources: [{ url: 'https://a', title: 'A' }] })
    expect(d.sources).toEqual([{ url: 'https://a', title: 'A' }])
    expect(d.searching).toBe(false)
  })

  it('records an error message', () => {
    let d = emptyDraft()
    d = applyEvent(d, { event: 'error', message: '上游异常' })
    expect(d.error).toBe('上游异常')
  })
})
