const STYLES = {
  high: { cls: 'bg-danger-50 text-danger-700 ring-danger-600/20', dot: 'bg-danger-600', text: 'High' },
  medium: { cls: 'bg-warn-50 text-warn-700 ring-warn-600/20', dot: 'bg-warn-600', text: 'Medium' },
}

/**
 * Alert severity. Props: severity ("high"|"medium"), className.
 */
export default function SeverityBadge({ severity, className = '' }) {
  const s = STYLES[severity] ?? STYLES.medium
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${s.cls} ${className}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} aria-hidden="true" />
      {s.text}
    </span>
  )
}
