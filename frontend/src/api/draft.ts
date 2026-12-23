import type { ChatEvent, Source } from '../types'

export type Draft = {
  content: string
  reasoning: string
  searching: boolean
  sources: Source[]
  error: string | null
  done: boolean
}

export function emptyDraft(): Draft {
  return {
    content: '',
    reasoning: '',
    searching: false,
    sources: [],
    error: null,
    done: false,
  }
}

export function applyEvent(draft: Draft, event: ChatEvent): Draft {
  switch (event.event) {
    case 'content':
      return { ...draft, content: draft.content + event.delta }
    case 'reasoning':
      return { ...draft, reasoning: draft.reasoning + event.delta }
    case 'search':
      if (event.sources) return { ...draft, sources: event.sources, searching: false }
      return { ...draft, searching: Boolean(event.status) }
    case 'done':
      return { ...draft, done: true, searching: false }
    case 'error':
      return { ...draft, error: event.message, done: true, searching: false }
    default:
      return draft
  }
}
