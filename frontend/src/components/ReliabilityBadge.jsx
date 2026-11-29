import { CircleCheck, CircleHelp, TriangleAlert } from 'lucide-react'

const STYLES = {
  confirmed: { cls: 'bg-ok-50 text-ok-700 ring-ok-600/20', Icon: CircleCheck, text: 'Confirmed' },
  likely: { cls: 'bg-warn-50 text-warn-700 ring-warn-600/20', Icon: CircleHelp, text: 'Likely' },
  unverified: { cls: 'bg-danger-50 text-danger-700 ring-danger-600/20', Icon: TriangleAlert, text: 'Unverified' },
}

/**
 * Verification status of a news incident. Props: label ("confirmed"|"likely"|"unverified"),
 * score (0-100, optional, shown after the label), className.
 * Icon plus text, never colour alone.
 */
export default function ReliabilityBadge({ label, score, className = '' }) {
  const s = STYLES[label] ?? STYLES.unverified
  const Icon = s.Icon
  const hasScore = score !== null && score !== undefined
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${s.cls} ${className}`}
      title={hasScore ? `Reliability score ${score} of 100` : undefined}
    >
      <Icon size={12} aria-hidden="true" />
      {s.text}
      {hasScore && <span className="tabular-nums opacity-80">· {score}</span>}
    </span>
  )
}
