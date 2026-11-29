import { Layers, MapPin } from 'lucide-react'
import ReliabilityBadge from '../../components/ReliabilityBadge.jsx'
import { formatRelative } from '../../utils/format.js'
import { headlineOf, placeOf, whenOf } from './mapUtils.js'

/** Newest-first list of incidents. Each row is a button that opens the detail panel. */
export default function IncidentList({ items, selectedId, onSelect }) {
  return (
    <ul className="divide-y divide-slate-100" aria-label="Incidents, newest first">
      {items.map((i) => {
        const selected = i.id === selectedId
        return (
          <li key={i.id}>
            <button
              type="button"
              data-incident-row={i.id}
              aria-current={selected ? 'true' : undefined}
              onClick={() => onSelect(i.id)}
              className={`block w-full px-4 py-3 text-left hover:bg-slate-50 ${selected ? 'bg-accent-50' : ''}`}
            >
              <span className="line-clamp-2 text-sm font-medium leading-snug text-slate-900">{headlineOf(i)}</span>
              <span className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                <ReliabilityBadge label={i.reliability_label} score={i.reliability_score} />
                {i.source_count > 1 && (
                  <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-accent-50 px-2 py-0.5 font-medium text-accent-700 ring-1 ring-inset ring-accent-200">
                    <Layers size={11} aria-hidden="true" />
                    {i.source_count} sources
                  </span>
                )}
              </span>
              <span className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500">
                {i.publisher && <span>{i.publisher}</span>}
                {(placeOf(i) || i.district) && (
                  <span className="inline-flex items-center gap-0.5">
                    <MapPin size={11} aria-hidden="true" />
                    {[placeOf(i), i.district].filter((v, idx, arr) => v && arr.indexOf(v) === idx).join(', ')}
                  </span>
                )}
                <span>{formatRelative(whenOf(i))}</span>
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
