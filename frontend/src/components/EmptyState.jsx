import { Inbox } from 'lucide-react'

/**
 * Empty / placeholder panel. Props: title (default "Nothing to show"), message (optional),
 * icon (lucide component, default Inbox), action (node, optional), className.
 */
export default function EmptyState({ title = 'Nothing to show', message, icon: Icon = Inbox, action, className = '' }) {
  return (
    <div className={`flex min-h-40 flex-col items-center justify-center gap-2 px-4 py-8 text-center ${className}`}>
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500" aria-hidden="true">
        <Icon size={20} />
      </span>
      <p className="text-sm font-semibold text-slate-900">{title}</p>
      {message && <p className="max-w-md text-sm text-slate-500">{message}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}
