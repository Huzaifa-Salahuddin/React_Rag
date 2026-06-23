import { Plus, Trash2, BookOpen } from 'lucide-react'

export default function Sidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  documents,
}) {
  const totalChunks = documents.reduce((sum, d) => sum + (d.chunks || 0), 0)

  return (
    <aside className="flex h-full w-64 flex-col bg-sidebar text-paper">
      <div className="p-3">
        <button
          onClick={onNewChat}
          className="flex w-full items-center gap-2 rounded-lg border border-white/10 px-3 py-2.5 text-sm font-medium text-paper/90 transition hover:bg-sidebarSoft"
        >
          <Plus size={16} />
          New chat
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2">
        {sessions.length === 0 && (
          <p className="px-2 py-4 text-xs text-white/40">No conversations yet.</p>
        )}
        <ul className="space-y-0.5">
          {sessions.map((s) => (
            <li key={s.id}>
              <button
                onClick={() => onSelectSession(s.id)}
                className={`group flex w-full items-center justify-between rounded-md border-l-2 px-2.5 py-2 text-left text-sm transition ${
                  s.id === activeSessionId
                    ? 'border-gold bg-sidebarSoft text-paper'
                    : 'border-transparent text-white/65 hover:bg-sidebarSoft/60 hover:text-white/90'
                }`}
              >
                <span className="truncate">{s.title}</span>
                <span
                  onClick={(e) => {
                    e.stopPropagation()
                    onDeleteSession(s.id)
                  }}
                  className="ml-2 shrink-0 rounded p-1 text-white/0 transition group-hover:text-white/40 hover:!text-red-300"
                >
                  <Trash2 size={13} />
                </span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="border-t border-white/10 p-3">
        <div className="flex items-center gap-2 text-xs text-white/50">
          <BookOpen size={14} className="text-gold" />
          <span>
            {documents.length} document{documents.length === 1 ? '' : 's'} indexed
            {documents.length > 0 && ` · ${totalChunks} chunks`}
          </span>
        </div>
      </div>
    </aside>
  )
}
