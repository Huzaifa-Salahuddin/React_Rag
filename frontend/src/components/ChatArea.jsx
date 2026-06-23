import { useEffect, useRef } from 'react'
import { Library } from 'lucide-react'
import MessageBubble from './MessageBubble.jsx'
import ComposerInput from './ComposerInput.jsx'

function Header({ sessionTitle, documentCount }) {
  return (
    <div className="flex h-14 shrink-0 items-center justify-between border-b border-hairline bg-panel px-5">
      <div className="flex items-center gap-2.5 overflow-hidden">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-accent text-white">
          <Library size={15} />
        </div>
        <div className="flex items-baseline gap-2 overflow-hidden">
          <span className="shrink-0 text-sm font-semibold text-ink">Knowledge Assistant</span>
          {sessionTitle && (
            <>
              <span className="shrink-0 text-hairline">·</span>
              <span className="truncate text-sm text-muted">{sessionTitle}</span>
            </>
          )}
        </div>
      </div>
      <span className="shrink-0 text-xs text-muted">
        {documentCount} document{documentCount === 1 ? '' : 's'} indexed
      </span>
    </div>
  )
}

function EmptyState({ documents }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-accentSoft text-accent">
        <Library size={22} />
      </div>
      <h2 className="text-lg font-semibold text-ink">Knowledge Assistant</h2>
      <p className="mt-1.5 max-w-sm text-sm text-muted">
        {documents.length > 0
          ? `Ready with ${documents.length} indexed document${documents.length === 1 ? '' : 's'}. Ask a question to get started.`
          : 'No documents indexed yet. Drop PDFs into the backend/documents folder and they will be picked up automatically.'}
      </p>
    </div>
  )
}

export default function ChatArea({ messages, documents, draft, setDraft, onSend, onStop, isStreaming, sessionTitle }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])

  return (
    <div className="flex h-full flex-1 flex-col bg-paper">
      <Header sessionTitle={sessionTitle} documentCount={documents.length} />
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <EmptyState documents={documents} />
        ) : (
          <div className="mx-auto flex max-w-2xl flex-col gap-4 px-4 py-6">
            {messages.map((m, i) => (
              <MessageBubble
                key={i}
                role={m.role}
                content={m.content}
                sources={m.sources}
                streaming={isStreaming && i === messages.length - 1 && m.role === 'assistant'}
              />
            ))}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <div className="mx-auto w-full max-w-2xl px-4 pb-5">
        <ComposerInput value={draft} onChange={setDraft} onSend={onSend} onStop={onStop} isStreaming={isStreaming} />
        <p className="mt-1.5 text-center text-[11px] text-muted/70">
          Answers are generated from your organization's indexed documents and may be incomplete.
        </p>
      </div>
    </div>
  )
}