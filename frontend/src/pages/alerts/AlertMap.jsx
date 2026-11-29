import { CircleMarker, Tooltip } from 'react-leaflet'
import BaseMap from '../../components/BaseMap.jsx'
import { formatPercent, formatPeriod } from '../../utils/format.js'
import { SEVERITY_COLORS, alertRadius } from './alertUtils.js'

/** Alert locations sized by percentage rise and coloured by severity. Alerts without coordinates are skipped. */
export default function AlertMap({ alerts }) {
  const located = alerts.filter((a) => Number.isFinite(a.lat) && Number.isFinite(a.lon))
  // Largest first so smaller circles stay clickable on top of larger ones at the same place.
  const ordered = [...located].sort((a, b) => alertRadius(b.change_pct) - alertRadius(a.change_pct))

  return (
    <div className="isolate">
      <BaseMap height="20rem" ariaLabel="Map of alert locations in Telangana. The alert feed lists the same alerts as text.">
        {ordered.map((a) => (
          <CircleMarker
            key={a.id}
            center={[a.lat, a.lon]}
            radius={alertRadius(a.change_pct)}
            pathOptions={{
              color: SEVERITY_COLORS[a.severity] ?? SEVERITY_COLORS.medium,
              weight: 1.5,
              fillColor: SEVERITY_COLORS[a.severity] ?? SEVERITY_COLORS.medium,
              fillOpacity: 0.35,
            }}
          >
            <Tooltip direction="top">
              <span className="block max-w-56 whitespace-normal text-xs leading-snug">
                <strong className="font-semibold">{a.scope_name}</strong>
                <br />
                {a.crime_label}
                <br />
                {formatPercent(a.change_pct, { digits: 0, signed: true })} ({formatPeriod(a.period)})
              </span>
            </Tooltip>
          </CircleMarker>
        ))}
      </BaseMap>
    </div>
  )
}
