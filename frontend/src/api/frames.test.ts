import { describe, expect, it } from 'vitest'
import { splitFrames } from './sse'

describe('splitFrames', () => {
  it('splits LF-separated frames', () => {
    const { frames, rest } = splitFrames('event: a\ndata: {}\n\nevent: b\ndata: {}')
    expect(frames).toHaveLength(1)
    expect(rest).toBe('event: b\ndata: {}')
  })

  it('splits CRLF-separated frames', () => {
    const { frames, rest } = splitFrames('event: a\r\ndata: {}\r\n\r\nevent: b')
    expect(frames).toHaveLength(1)
    expect(rest).toBe('event: b')
  })
})
