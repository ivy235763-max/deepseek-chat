import { setToken } from '../api/client'

export default function ChatPage({ onLogout }: { onLogout: () => void }) {
  return (
    <div className="chat-shell">
      <div className="placeholder">已登录。聊天界面开发中…</div>
      <button
        className="link"
        onClick={() => {
          setToken(null)
          onLogout()
        }}
      >
        退出登录
      </button>
    </div>
  )
}
