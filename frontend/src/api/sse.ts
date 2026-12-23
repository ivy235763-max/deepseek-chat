import type { ChatEvent } from '../types'

/** Parse one SSE frame ("event: x\ndata: {...}") into a typed event. */
export function parseSseFrame(frame: string): ChatEvent | null {
  const lines = frame.split(/\r?\n/)
  let event = ''
  const dataLines: string[] = []
  for (const line of lines) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (!event || dataLines.length === 0) return null
  const payload = JSON.parse(dataLines.join('\n'))
  return { event, ...payload } as ChatEvent
}

export type StreamChatOpts = {
  conversationId: number
  body: {
    content: string
    thinking: boolean
    web_search: boolean
    model: string
  }
  token: string
  signal?: AbortSignal
}

export async function* streamChat(opts: StreamChatOpts): AsyncGenerator<ChatEvent> {
  const res = await fetch(`/api/conversations/${opts.conversationId}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${opts.token}`,
    },
    body: JSON.stringify(opts.body),
    signal: opts.signal,
  })

  if (!res.ok || !res.body) {
    yield { event: 'error', message: `请求失败（${res.status}）` }
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (value) buffer += decoder.decode(value, { stream: true })
    if (done && !buffer.trim()) break

    let sep = buffer.indexOf('\n\n')
    while (sep !== -1) {
      const frame = buffer.slice(0, sep)
      buffer = buffer.slice(sep + 2)
      const parsed = parseSseFrame(frame)
      if (parsed) {
        yield parsed
        if (parsed.event === 'done' || parsed.event === 'error') return
      }
      sep = buffer.indexOf('\n\n')
    }
    if (done) break
  }
}
