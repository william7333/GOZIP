import { useEffect, useRef, useState } from 'react'
import { sendChatQuestion, type Recommendation } from '@/api/chatApi'

interface Message {
  id: string
  type: 'user' | 'ai'
  content: string
  timestamp: Date
}

interface ChatSession {
  id: string
  title: string
  messages: Message[]
  updatedAt: Date
  recommendation?: Recommendation
}

interface History {
  sessions: ChatSession[]
  current: string | null
}

function readHistory(key: string): History {
  try {
    const raw = localStorage.getItem(key)
    if (raw) {
      const saved: History = JSON.parse(raw)
      const sessions = saved.sessions.map(session => ({
        ...session,
        updatedAt: new Date(session.updatedAt),
        messages: session.messages.map(m => ({ ...m, timestamp: new Date(m.timestamp) })),
      }))
      return { sessions, current: sessions.some(s => s.id === saved.current) ? saved.current : null }
    }
  } catch {
    // A damaged or unavailable browser cache should not block a new conversation.
  }
  return { sessions: [], current: null }
}

// Mount once per owner. Never attach legacy, unowned history to a login.
export function useChat(owner: string) {
  const key = `gozip:chats:${owner}`
  const [history, setHistory] = useState(() => readHistory(key))
  const requests = useRef(new Map<string, AbortController>())
  const [pending, setPending] = useState<string[]>([])
  const [storageError, setStorageError] = useState(false)
  const active = history.sessions.find(session => session.id === history.current)
  const [showChatbotFilter, setShowChatbotFilter] = useState(!!active)

  useEffect(() => {
    try {
      if (history.sessions.length) localStorage.setItem(key, JSON.stringify(history))
      else localStorage.removeItem(key)
      setStorageError(false)
    } catch {
      setStorageError(true)
    }
  }, [history, key])

  useEffect(() => {
    const running = requests.current
    return () => running.forEach(controller => controller.abort())
  }, [])

  function select(id: string | null) {
    setHistory(prev => ({ ...prev, current: id }))
    setShowChatbotFilter(!!id)
  }

  function remove(id: string) {
    requests.current.get(id)?.abort()
    setHistory(prev => ({
      sessions: prev.sessions.filter(s => s.id !== id),
      current: prev.current === id ? null : prev.current,
    }))
    if (history.current === id) setShowChatbotFilter(false)
  }

  async function send(text: string) {
    const content = text.trim()
    const id = active?.id ?? crypto.randomUUID()
    if (!content || requests.current.has(id)) return
    const controller = new AbortController()
    requests.current.set(id, controller)
    setPending(prev => [...prev, id])
    setShowChatbotFilter(true)
    const timestamp = new Date()
    const message: Message = { id: crypto.randomUUID(), type: 'user', content, timestamp }
    const session: ChatSession = {
      id, title: active?.title ?? content.slice(0, 30), updatedAt: timestamp,
      messages: [...(active?.messages ?? []), message],
    }
    setHistory(prev => ({ current: id, sessions: [session, ...prev.sessions.filter(s => s.id !== id)] }))

    let answer = '응답 중 오류가 발생했습니다. 다시 시도해주세요.'
    let recommendation: Recommendation | undefined
    try {
      const data = await sendChatQuestion(content, id, owner, controller.signal)
      answer = data.answer || answer
      if (data.filter_info) {
        recommendation = {
          filter: data.filter_info,
          numbers: (data.properties ?? []).map(item => String(item.id)).slice(0, 20),
        }
      }
    } catch {
      if (controller.signal.aborted) return
    } finally {
      requests.current.delete(id)
      setPending(prev => prev.filter(value => value !== id))
    }
    if (controller.signal.aborted) return
    const reply: Message = { id: crypto.randomUUID(), type: 'ai', content: answer, timestamp: new Date() }
    setHistory(prev => ({
      ...prev,
      sessions: prev.sessions.map(s => s.id === id
        ? { ...s, messages: [...s.messages, reply], updatedAt: reply.timestamp, recommendation }
        : s),
    }))
  }

  return {
    sessions: history.sessions, active, select, remove, send, storageError,
    isLoading: !!active && pending.includes(active.id),
    showChatbotFilter, toggle: () => setShowChatbotFilter(value => !value),
  }
}
