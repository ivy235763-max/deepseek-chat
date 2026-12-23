import type { Conversation, Message, User } from '../types'

const TOKEN_KEY = 'ds_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init.headers as Record<string, string> | undefined),
  }
  if (token) headers.Authorization = `Bearer ${token}`

  const res = await fetch(path, { ...init, headers })
  if (!res.ok) {
    let detail = res.status === 401 ? '登录状态已失效，请重新登录' : `请求失败（${res.status}）`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* non-JSON error body */
    }
    // A 401 on a guarded call means the stored token is dead; clear it.
    // Login/register 401s are bad credentials, not expiry — keep the token.
    if (res.status === 401 && token) setToken(null)
    throw new ApiError(res.status, detail)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

type AuthResponse = { token: string; user: User }

export const authApi = {
  register: (username: string, password: string) =>
    api<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  login: (username: string, password: string) =>
    api<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => api<User>('/api/auth/me'),
}

export const convApi = {
  list: () => api<Conversation[]>('/api/conversations'),
  create: () => api<Conversation>('/api/conversations', { method: 'POST', body: '{}' }),
  patch: (id: number, patch: { title?: string; model?: string }) =>
    api<Conversation>(`/api/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
  remove: (id: number) =>
    api<void>(`/api/conversations/${id}`, { method: 'DELETE' }),
  messages: (id: number) => api<Message[]>(`/api/conversations/${id}/messages`),
}
