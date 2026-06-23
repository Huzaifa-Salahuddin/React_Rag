const BASE = '/api'

export async function getSessions() {
  const res = await fetch(`${BASE}/sessions`)
  if (!res.ok) throw new Error('Failed to load sessions')
  return res.json()
}

export async function createSession() {
  const res = await fetch(`${BASE}/sessions`, { method: 'POST' })
  if (!res.ok) throw new Error('Failed to create session')
  return res.json()
}

export async function deleteSession(id) {
  await fetch(`${BASE}/sessions/${id}`, { method: 'DELETE' })
}

export async function getMessages(sessionId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/messages`)
  if (!res.ok) throw new Error('Failed to load messages')
  return res.json()
}

export async function getDocuments() {
  const res = await fetch(`${BASE}/documents`)
  if (!res.ok) throw new Error('Failed to load documents')
  return res.json()
}

/**
 * Sends a message and streams the reply back as it's generated.
 * The backend emits newline-delimited JSON events:
 *   {"type": "sources", "sources": [...]}
 *   {"type": "token", "content": "..."}   (repeated, one per generated fragment)
 *   {"type": "error", "message": "..."}
 *   {"type": "done"}     -- finished normally
 *   {"type": "stopped"}  -- finished early because of a stop request
 */
export async function streamChat(
  sessionId,
  requestId,
  message,
  { onSources, onToken, onDone, onError, onAbort, signal } = {}
) {
  let res
  try {
    res = await fetch(`${BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, request_id: requestId, message }),
      signal,
    })
  } catch (err) {
    if (err.name === 'AbortError') {
      onAbort?.()
      return
    }
    onError?.(err)
    return
  }

  if (!res.ok || !res.body) {
    onError?.(new Error(`Request failed (${res.status})`))
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      let newlineIndex
      while ((newlineIndex = buffer.indexOf('\n')) !== -1) {
        const line = buffer.slice(0, newlineIndex).trim()
        buffer = buffer.slice(newlineIndex + 1)
        if (!line) continue

        let event
        try {
          event = JSON.parse(line)
        } catch {
          continue // ignore a partial/garbled line, next chunk will complete it
        }

        if (event.type === 'sources') onSources?.(event.sources)
        else if (event.type === 'token') onToken?.(event.content)
        else if (event.type === 'error') onError?.(new Error(event.message))
        else if (event.type === 'done' || event.type === 'stopped') onDone?.(event.type)
      }
    }
  } catch (err) {
    if (err.name === 'AbortError') {
      onAbort?.()
      return
    }
    onError?.(err)
  }
}

/** Tells the backend to stop generating a specific in-flight reply. */
export async function stopChat(requestId) {
  try {
    await fetch(`${BASE}/chat/stop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ request_id: requestId }),
    })
  } catch {
    /* best-effort -- the client-side abort already stops the UI either way */
  }
}
