import { Info } from 'lucide-react'

/**
 * Small muted note for provenance / caveats. Props: children, className.
 */
export default function Disclaimer({ children, className = '' }) {
  return (
    <p className={`flex items-start gap-1.5 text-xs leading-relaxed text-slate-500 ${className}`}>
      <Info size={13} className="mt-0.5 shrink-0" aria-hidden="true" />
      <span>{children}</span>
    </p>
  )
}
