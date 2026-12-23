import { useState } from 'react'
import { getToken } from './api/client'
import AuthPage from './pages/AuthPage'
import ChatPage from './pages/ChatPage'

export default function App() {
  const [authed, setAuthed] = useState<boolean>(() => Boolean(getToken()))

  if (!authed) return <AuthPage onAuthed={() => setAuthed(true)} />
  return <ChatPage onLogout={() => setAuthed(false)} />
}
