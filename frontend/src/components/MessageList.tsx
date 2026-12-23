import Markdown from './Markdown'
import Sources from './Sources'
import ThinkingPanel from './ThinkingPanel'
import type { Draft } from '../api/draft'
import type { Message } from '../types'

type Props = {
  messages: Message[]
  draft: Draft | null
  pendingUser: string | null
  ref: React.RefObject<HTMLDivElement | null>
}

export default function MessageList({ messages, draft, pendingUser, ref }: Props) {
  return (
    <div className="messages" ref={ref}>
      {messages.length === 0 && !draft && !pendingUser && (
        <div className="empty-hint">在下方输入你的问题，开始与 DeepSeek 对话</div>
      )}
      {messages.map((m) =>
        m.role === 'user' ? (
          <div className="row user" key={m.id}>
            <div className="bubble user">{m.content}</div>
          </div>
        ) : (
          <div className="row assistant" key={m.id}>
            <div className="bubble assistant">
              {m.reasoning && <ThinkingPanel text={m.reasoning} streaming={false} />}
              <Markdown text={m.content} />
              {m.sources && m.sources.length > 0 && <Sources sources={m.sources} />}
            </div>
          </div>
        ),
      )}

      {pendingUser && (
        <div className="row user">
          <div className="bubble user">{pendingUser}</div>
        </div>
      )}

      {draft && (
        <div className="row assistant">
          <div className="bubble assistant">
            {draft.reasoning && (
              <ThinkingPanel text={draft.reasoning} streaming={!draft.done} />
            )}
            {draft.searching && <div className="status-bar">正在联网搜索…</div>}
            {draft.content && <Markdown text={draft.content} />}
            {!draft.content && !draft.reasoning && !draft.error && (
              <div className="status-bar">思考中…</div>
            )}
            {draft.error && <div className="error">{draft.error}</div>}
            {draft.sources.length > 0 && <Sources sources={draft.sources} />}
          </div>
        </div>
      )}
    </div>
  )
}
