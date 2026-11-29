/**
 * Loading placeholder. Props: label (default "Loading…"), height (CSS min-height class, default "min-h-40"),
 * className. Announces itself to screen readers.
 */
export default function LoadingState({ label = 'Loading…', height = 'min-h-40', className = '' }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex ${height} flex-col items-center justify-center gap-3 text-sm text-slate-500 ${className}`}
    >
      <span
        className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-accent-700"
        aria-hidden="true"
      />
      {label}
    </div>
  )
}
