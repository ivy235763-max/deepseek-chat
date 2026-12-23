export type Source = { url: string; title: string | null }

export type ChatEvent =
  | { event: 'reasoning'; delta: string }
  | { event: 'content'; delta: string }
  | { event: 'search'; status?: string; sources?: Source[] }
  | { event: 'done'; message_id: number; conversation_id: number }
  | { event: 'error'; message: string }

export type User = { id: number; username: string }

export type Conversation = {
  id: number
  title: string
  model: string
  created_at: string
  updated_at: string
}

export type Message = {
  id: number
  role: 'user' | 'assistant'
  content: string
  reasoning: string | null
  sources: Source[] | null
  created_at: string
}
