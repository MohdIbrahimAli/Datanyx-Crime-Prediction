import { RefreshCw, TriangleAlert } from 'lucide-react'

/**
 * Error panel with retry. Props: message (string), onRetry (function, optional; hides the button if omitted),
 * title (default "Couldn't load this data"), className.
 */
export default function ErrorState({ message, onRetry, title = "Couldn't load this data", className = '' }) {
  return (
    <div
      role="alert"
      className={`flex min-h-40 flex-col items-center justify-center gap-2 px-4 py-8 text-center ${className}`}
    >
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-danger-50 text-danger-700" aria-hidden="true">
        <TriangleAlert size={20} />
      </span>
      <p className="text-sm font-semibold text-slate-900">{title}</p>
      {message && <p className="max-w-md text-sm text-slate-500">{message}</p>}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-card hover:bg-slate-50"
        >
          <RefreshCw size={14} aria-hidden="true" />
          Try again
        </button>
      )}
    </div>
  )
}
