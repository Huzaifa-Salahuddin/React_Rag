import { useEffect, useState, useCallback, useRef } from 'react'
import Sidebar from './components/Sidebar.jsx'
import Header from './components/Header.jsx'
import ChatArea from './components/ChatArea.jsx'
import {
  getSessions,
  createSession,
  deleteSession,
  getMessages,
  getDocuments,
  streamChat,
  stopChat,
} from './api.js'

export default function App() {
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [documents, setDocuments] = useState([])

  // Tracks the request currently being streamed, so the Stop button can
  // both abort the browser-side fetch and tell the backend to cancel it.
  const activeRequestIdRef = useRef(null)
  const abortControllerRef = useRef(null)

  const refreshSessions = useCallback(async () => {
    try {
      setSessions(await getSessions())
    } catch {
      /* backend not reachable yet, ignore */
    }
  }, [])

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await getDocuments()
      setDocuments(data.documents || [])
    } catch {
      /* backend not reachable yet, ignore */
    }
  }, [])

  useEffect(() => {
    refreshSessions()
    refreshDocuments()
    // Poll document status periodically so newly-dropped PDFs show up
    // without needing a page refresh once the backend re-indexes them.
    const interval = setInterval(refreshDocuments, 60000)
    return () => clearInterval(interval)
  }, [refreshSessions, refreshDocuments])

  const handleSelectSession = useCallback(async (id) => {
    setActiveSessionId(id)
    try {
      const msgs = await getMessages(id)
      setMessages(msgs.map((m) => ({ role: m.role, content: m.content, sources: m.sources })))
    } catch {
      setMessages([])
    }
  }, [])

  const handleNewChat = useCallback(() => {
    setActiveSessionId(null)
    setMessages([])
    setDraft('')
  }, [])

  const handleDeleteSession = useCallback(
    async (id) => {
      await deleteSession(id)
      if (id === activeSessionId) handleNewChat()
      refreshSessions()
    },
    [activeSessionId, handleNewChat, refreshSessions]
  )

  const handleSend = useCallback(async () => {
    const text = draft.trim()
    if (!text || isStreaming) return

    let sessionId = activeSessionId
    if (!sessionId) {
      const session = await createSession()
      sessionId = session.id
      setActiveSessionId(sessionId)
      setSessions((prev) => [session, ...prev])
    }

    const requestId = crypto.randomUUID()
    const controller = new AbortController()
    activeRequestIdRef.current = requestId
    abortControllerRef.current = controller

    setDraft('')
    setMessages((prev) => [...prev, { role: 'user', content: text }, { role: 'assistant', content: '', sources: [] }])
    setIsStreaming(true)

    await streamChat(sessionId, requestId, text, {
      signal: controller.signal,
      onSources: (sources) => {
        setMessages((prev) => {
          const next = [...prev]
          next[next.length - 1] = { ...next[next.length - 1], sources }
          return next
        })
      },
      onToken: (token) => {
        setMessages((prev) => {
          const next = [...prev]
          const last = next[next.length - 1]
          next[next.length - 1] = { ...last, content: last.content + token }
          return next
        })
      },
      onError: (err) => {
        setMessages((prev) => {
          const next = [...prev]
          next[next.length - 1] = {
            ...next[next.length - 1],
            content: `Something went wrong talking to the model: ${err.message}`,
          }
          return next
        })
        setIsStreaming(false)
        activeRequestIdRef.current = null
      },
      onAbort: () => {
        // User clicked Stop -- whatever text streamed in so far is kept as-is.
        setIsStreaming(false)
        activeRequestIdRef.current = null
      },
      onDone: () => {
        setIsStreaming(false)
        activeRequestIdRef.current = null
        refreshSessions()
      },
    })
  }, [draft, activeSessionId, isStreaming, refreshSessions])

  const handleStop = useCallback(() => {
    abortControllerRef.current?.abort()
    if (activeRequestIdRef.current) stopChat(activeRequestIdRef.current)
    setIsStreaming(false)
  }, [])

  return (
    <div className="flex h-screen w-screen overflow-hidden">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        onDeleteSession={handleDeleteSession}
        documents={documents}
      />
      <ChatArea
        messages={messages}
        documents={documents}
        draft={draft}
        setDraft={setDraft}
        onSend={handleSend}
        onStop={handleStop}
        isStreaming={isStreaming}
        sessionTitle={sessions.find((s) => s.id === activeSessionId)?.title}
      />
    </div>
  )
}
