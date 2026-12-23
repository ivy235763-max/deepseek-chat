import type { Conversation } from '../types'

type Props = {
  conversations: Conversation[]
  activeId: number | null
  onSelect: (id: number) => void
  onCreate: () => void
  onRename: (id: number, title: string) => void
  onDelete: (id: number) => void
}

export default function Sidebar({
  conversations,
  activeId,
  onSelect,
  onCreate,
  onRename,
  onDelete,
}: Props) {
  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <span className="brand" style={{ fontSize: 16 }}>DeepSeek Chat</span>
        <button onClick={onCreate}>新会话</button>
      </div>
      <div className="conv-list">
        {conversations.map((c) => (
          <div
            key={c.id}
            className={`conv-item ${c.id === activeId ? 'active' : ''}`}
            onDoubleClick={(e) => {
              const title = prompt('重命名会话', c.title)
              if (title && title.trim()) onRename(c.id, title.trim())
              e.preventDefault()
            }}
          >
            <span className="conv-title" onClick={() => onSelect(c.id)}>
              {c.title}
            </span>
            <button
              className="del"
              title="删除会话"
              onClick={(e) => {
                e.stopPropagation()
                if (confirm(`删除「${c.title}」？此操作不可撤销。`)) onDelete(c.id)
              }}
            >
              ✕
            </button>
          </div>
        ))}
        {conversations.length === 0 && (
          <div className="empty-hint">还没有会话，点「新会话」开始</div>
        )}
      </div>
    </aside>
  )
}
