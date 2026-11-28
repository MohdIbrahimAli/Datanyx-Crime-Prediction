import { BookMarked, ExternalLink } from 'lucide-react'

/**
 * Marks a figure as quoted from an external source (not computed by this system).
 * Props: source (name, e.g. "Telangana Police review"), url (optional; makes it a new-tab link), className.
 * Use next to any number that comes from /api/official-reference.
 */
export default function CitedBadge({ source, url, className = '' }) {
  const body = (
    <>
      <BookMarked size={12} aria-hidden="true" />
      <span>Cited: {source || 'source not stated'}</span>
      {url && <ExternalLink size={11} aria-hidden="true" />}
    </>
  )
  const cls = `inline-flex max-w-full items-center gap-1 rounded-md border border-dashed border-slate-300 bg-white px-1.5 py-0.5 text-xs font-medium text-slate-600 ${className}`
  return url ? (
    <a href={url} target="_blank" rel="noopener noreferrer" className={`${cls} hover:border-accent-700 hover:text-accent-700`}>
      {body}
    </a>
  ) : (
    <span className={cls}>{body}</span>
  )
}
