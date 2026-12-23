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
  try {
    const payload = JSON.parse(dataLines.join('\n'))
    return { event, ...payload } as ChatEvent
  } catch {
    return null // a truncated frame must not kill the stream
  }
}

const FRAME_SEP = /(\r?\n\r?\n)/

/** Split a buffer into complete frames, returning the trailing partial. */
export function splitFrames(buffer: string): { frames: string[]; rest: string } {
  const frames: string[] = []
  while (true) {
    const match = FRAME_SEP.exec(buffer)
    if (!match || match.index === undefined) break
    frames.push(buffer.slice(0, match.index))
    buffer = buffer.slice(match.index + match[0].length)
  }
  return { frames, rest: buffer }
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

    const { frames, rest } = splitFrames(buffer)
    buffer = rest
    for (const frame of frames) {
      const parsed = parseSseFrame(frame)
      if (parsed) {
        yield parsed
        if (parsed.event === 'done' || parsed.event === 'error') return
      }
    }
    if (done) break
  }

  // Some servers omit the final blank line; flush any complete-looking frame.
  const trailing = parseSseFrame(buffer)
  if (trailing) yield trailing
}
