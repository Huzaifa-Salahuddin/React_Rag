import { FileText } from 'lucide-react'

function SourceChips({ sources }) {
  if (!sources || sources.length === 0) return null

  // De-duplicate by source+page so the same chunk isn't shown twice
  const seen = new Set()
  const unique = sources.filter((s) => {
    const key = `${s.source}-${s.page}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })

  return (
    <div className="mt-2.5 flex flex-wrap gap-1.5">
      {unique.map((s, i) => (
        <span
          key={i}
          className="inline-flex items-center gap-1 rounded border border-hairline bg-panel px-1.5 py-0.5 font-mono text-[11px] text-muted"
        >
          <FileText size={11} className="text-accent" />
          {s.source}
          {s.page != null && <span className="text-muted/70">· p.{s.page}</span>}
        </span>
      ))}
    </div>
  )
}

export default function MessageBubble({ role, content, sources, streaming }) {
  const isUser = role === 'user'

  return (
    <div className={`message-enter flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[75%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${
          isUser
            ? 'bg-accent text-white'
            : 'bg-panel text-ink border border-hairline'
        }`}
      >
        <span className="whitespace-pre-wrap">{content}</span>
        {streaming && <span className="cursor-blink ml-0.5 inline-block w-1.5 bg-current align-middle">&nbsp;</span>}
        {!isUser && !streaming && <SourceChips sources={sources} />}
      </div>
    </div>
  )
}
