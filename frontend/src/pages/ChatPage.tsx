import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, convApi, getToken, setToken } from '../api/client'
import { applyEvent, emptyDraft, type Draft } from '../api/draft'
import { streamChat } from '../api/sse'
import type { ChatEvent, Conversation, Message } from '../types'
import Composer from '../components/Composer'
import MessageList from '../components/MessageList'
import Sidebar from '../components/Sidebar'

export default function ChatPage({ onLogout }: { onLogout: () => void }) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState<Draft | null>(null)
  const [pendingUser, setPendingUser] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [thinking, setThinking] = useState(false)
  const [webSearch, setWebSearch] = useState(false)
  const [model, setModel] = useState('deepseek-flash')
  const [banner, setBanner] = useState('')

  const abortRef = useRef<AbortController | null>(null)
  const activeIdRef = useRef<number | null>(null)
  const draftRef = useRef<Draft | null>(null)
  const rafRef = useRef<number | null>(null)
  const listRef = useRef<HTMLDivElement | null>(null)

  const handleAuthFailure = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        setToken(null)
        onLogout()
      }
    },
    [onLogout],
  )

  const refreshConversations = useCallback(async () => {
    try {
      const rows = await convApi.list()
      setConversations(rows)
      return rows
    } catch (err) {
      handleAuthFailure(err)
      return null
    }
  }, [handleAuthFailure])

  useEffect(() => {
    refreshConversations()
  }, [refreshConversations])

  const loadMessages = useCallback(
    async (id: number) => {
      try {
        const rows = await convApi.messages(id)
        setMessages(rows)
      } catch (err) {
        handleAuthFailure(err)
      }
    },
    [handleAuthFailure],
  )

  function selectConversation(id: number) {
    // Abort any in-flight stream so its deltas cannot leak into the new view.
    abortRef.current?.abort()
    abortRef.current = null
    draftRef.current = null
    activeIdRef.current = id
    setActiveId(id)
    setDraft(null)
    setPendingUser(null)
    setBanner('')
    const conv = conversations.find((c) => c.id === id)
    if (conv) setModel(conv.model)
    loadMessages(id)
  }

  async function createConversation() {
    try {
      const conv = await convApi.create()
      setConversations((prev) => [conv, ...prev])
      selectConversation(conv.id)
    } catch (err) {
      handleAuthFailure(err)
    }
  }

  async function renameConversation(id: number, title: string) {
    try {
      const updated = await convApi.patch(id, { title })
      setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)))
    } catch (err) {
      handleAuthFailure(err)
    }
  }

  async function deleteConversation(id: number) {
    try {
      await convApi.remove(id)
      setConversations((prev) => prev.filter((c) => c.id !== id))
      if (activeId === id) {
        setActiveId(null)
        activeIdRef.current = null
        setMessages([])
        setDraft(null)
        setPendingUser(null)
      }
    } catch (err) {
      handleAuthFailure(err)
    }
  }

  async function changeModel(next: string) {
    setModel(next)
    if (activeId) {
      try {
        const updated = await convApi.patch(activeId, { model: next })
        setConversations((prev) => prev.map((c) => (c.id === activeId ? updated : c)))
      } catch (err) {
        handleAuthFailure(err)
      }
    }
  }

  // Coalesce stream deltas into one render per animation frame.
  function scheduleRender() {
    if (rafRef.current !== null) return
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null
      setDraft(draftRef.current ? { ...draftRef.current } : null)
    })
  }

  function scrollToBottom() {
    const el = listRef.current
    if (!el) return
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120
    if (nearBottom) el.scrollTop = el.scrollHeight
  }

  useEffect(() => {
    scrollToBottom()
  }, [draft, messages, pendingUser])

  async function send() {
    const content = input.trim()
    if (!content || draftRef.current !== null) return

    let id = activeId
    if (!id) {
      try {
        const conv = await convApi.create()
        setConversations((prev) => [conv, ...prev])
        setActiveId(conv.id)
        id = conv.id
      } catch (err) {
        handleAuthFailure(err)
        return
      }
    }

    setBanner('')
    setInput('')
    setPendingUser(content)
    draftRef.current = emptyDraft()
    setDraft(draftRef.current)

    const controller = new AbortController()
    abortRef.current = controller

    try {
      for await (const ev of streamChat({
        conversationId: id,
        body: { content, thinking, web_search: webSearch, model },
        token: getToken() ?? '',
        signal: controller.signal,
      })) {
        applyToDraft(ev)
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setBanner(err instanceof Error ? err.message : '网络异常')
      }
    }

    abortRef.current = null
    draftRef.current = null
    setDraft(null)
    setPendingUser(null)

    // Only refresh this conversation's view if the user has not switched away.
    if (id && activeIdRef.current === id) {
      await loadMessages(id)
    }
    await refreshConversations()
  }

  function applyToDraft(ev: ChatEvent) {
    const next = applyEvent(draftRef.current ?? emptyDraft(), ev)
    draftRef.current = next
    scheduleRender()
  }

  function stop() {
    abortRef.current?.abort()
    abortRef.current = null
  }

  function logout() {
    setToken(null)
    onLogout()
  }

  const activeConversation = conversations.find((c) => c.id === activeId)

  return (
    <div className="chat-shell">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={selectConversation}
        onCreate={createConversation}
        onRename={renameConversation}
        onDelete={deleteConversation}
      />
      <div className="main">
        <div className="topbar">
          <span>{activeConversation?.title ?? 'DeepSeek Chat'}</span>
          <span className="spacer" />
          <span style={{ color: 'var(--muted)', fontSize: 13 }}>
            {model === 'deepseek-v4-pro' ? 'V4 Pro' : 'Flash'}
          </span>
          <button className="link" onClick={logout}>退出登录</button>
        </div>
        {banner && <div className="banner">{banner}</div>}
        <MessageList
          messages={messages}
          draft={draft}
          pendingUser={pendingUser}
          ref={listRef}
        />
        <Composer
          value={input}
          onChange={setInput}
          onSend={send}
          onStop={stop}
          streaming={Boolean(draft)}
          thinking={thinking}
          onThinking={setThinking}
          webSearch={webSearch}
          onWebSearch={setWebSearch}
          model={model}
          onModel={changeModel}
        />
      </div>
    </div>
  )
}
