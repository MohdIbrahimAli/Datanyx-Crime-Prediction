import L from 'leaflet'
import { Fragment } from 'react'
import { CircleMarker, Marker, Pane, Tooltip } from 'react-leaflet'
import { RELIABILITY_COLORS } from './mapUtils.js'

const AREA_STROKE = '#334155'

/** Text-only Leaflet icon for the ring's count (no image assets needed). */
const countIcon = (n) => L.divIcon({ className: 'area-count', html: String(n), iconSize: [24, 16], iconAnchor: [12, 8] })

/**
 * Reports located only to a district or police unit, drawn as one dashed ring per area with its count,
 * never as exact pins. Clicking a ring filters the list to that district.
 */
export default function AreaLayer({ groups, onDistrict }) {
  return (
    <Pane name="incident-areas" style={{ zIndex: 440 }}>
      {groups.map((g) => {
        const n = g.incidents.length
        const top = ['confirmed', 'likely', 'unverified'].find((k) => g.counts[k] === Math.max(...Object.values(g.counts)))
        const where = g.precision === 'unit' ? 'police unit area' : 'district'
        return (
          <Fragment key={g.key}>
          <CircleMarker
            center={[g.lat, g.lon]}
            radius={10 + Math.sqrt(n) * 4}
            pathOptions={{
              color: AREA_STROKE,
              weight: 1.5,
              dashArray: '4 4',
              fillColor: RELIABILITY_COLORS[top] ?? RELIABILITY_COLORS.likely,
              fillOpacity: 0.18,
            }}
            eventHandlers={{ click: () => g.district && onDistrict?.(g.district) }}
          >
            <Tooltip direction="top" offset={[0, -12]}>
              <span className="block max-w-56 whitespace-normal text-xs leading-snug">
                <strong className="font-semibold">
                  {n} report{n === 1 ? '' : 's'} · {g.district ?? 'Unknown district'}
                </strong>
                <br />
                Located only to the {where}, not an exact spot.
                <br />
                {g.counts.confirmed} confirmed · {g.counts.likely} likely · {g.counts.unverified} unverified
                {g.district ? <><br />Click to list them.</> : null}
              </span>
            </Tooltip>
          </CircleMarker>
          <Marker position={[g.lat, g.lon]} icon={countIcon(n)} interactive={false} keyboard={false} />
          </Fragment>
        )
      })}
    </Pane>
  )
}
