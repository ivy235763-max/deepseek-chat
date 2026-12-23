import { describe, expect, it, vi } from 'vitest'
import { api, setToken } from './client'
import { parseSseFrame } from './sse'

function mockFetch(status: number, body: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  )
}

describe('api error handling', {
}, () => {
  it('surfaces the backend detail for a 401 (wrong password)', async () => {
    mockFetch(401, { detail: '用户名或密码错误' })
    await expect(api('/api/auth/login', { method: 'POST' })).rejects.toThrow(
      '用户名或密码错误',
    )
  })

  it('still reports the auth-expiry message for a guarded call without a token', async () => {
    setToken('stale')
    mockFetch(401, { detail: '登录状态无效，请重新登录' })
    await expect(api('/api/conversations')).rejects.toThrow('登录状态无效，请重新登录')
  })
})

describe('parseSseFrame', () => {
  it('tolerates CRLF line endings inside a frame', () => {
    expect(parseSseFrame('event: content\r\ndata: {"delta":"a"}')).toEqual({
      event: 'content',
      delta: 'a',
    })
  })

  it('returns null rather than throwing on malformed JSON', () => {
    expect(parseSseFrame('event: content\ndata: {oops')).toBeNull()
  })
})
