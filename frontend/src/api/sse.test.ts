import { describe, expect, it } from 'vitest'
import { parseSseFrame } from './sse'

describe('parseSseFrame', () => {
  it('parses an event and JSON data', () => {
    expect(parseSseFrame('event: content\ndata: {"delta":"你好"}')).toEqual({
      event: 'content',
      delta: '你好',
    })
  })

  it('parses a search event carrying sources', () => {
    expect(
      parseSseFrame('event: search\ndata: {"sources":[{"url":"https://a","title":"A"}]}'),
    ).toEqual({
      event: 'search',
      sources: [{ url: 'https://a', title: 'A' }],
    })
  })

  it('parses a done event', () => {
    expect(
      parseSseFrame('event: done\ndata: {"message_id":7,"conversation_id":1}'),
    ).toEqual({ event: 'done', message_id: 7, conversation_id: 1 })
  })

  it('returns null for a keep-alive or empty frame', () => {
    expect(parseSseFrame('')).toBeNull()
    expect(parseSseFrame(': ping')).toBeNull()
  })
})
