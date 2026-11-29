import { useEffect, useRef } from 'react'
import { CircleMarker, Pane, Tooltip, useMap } from 'react-leaflet'
import { RELIABILITY_COLORS, headlineOf } from './mapUtils.js'

const LABELS = { confirmed: 'Confirmed', likely: 'Likely', unverified: 'Unverified' }

/** Pans to the selected incident, keeping the current zoom unless the map is zoomed far out. */
function PanToSelected({ position }) {
  const map = useMap()
  const [lat, lon] = position ?? []
  useEffect(() => {
    if (lat === undefined) return
    map.flyTo([lat, lon], Math.max(map.getZoom(), 8), { duration: 0.6 })
  }, [map, lat, lon])
  return null
}

/**
 * News incidents as circle markers coloured by reliability. Corroborated stories (source_count > 1)
 * are drawn a little larger. `placed` comes from placeIncidents().
 */
export default function IncidentLayer({ placed, selectedId, onSelect }) {
  const selected = placed.find((p) => p.incident.id === selectedId)
  const layers = useRef(new Map())

  // Leaflet stacks paths in the order they were added, so lift the selected marker explicitly.
  useEffect(() => {
    layers.current.get(selectedId)?.bringToFront()
  }, [selectedId])

  return (
    <>
      <Pane name="incidents" style={{ zIndex: 450 }}>
        {placed.map(({ incident, position }) => {
          const isSelected = incident.id === selectedId
          const color = RELIABILITY_COLORS[incident.reliability_label] ?? RELIABILITY_COLORS.unverified
          const radius = (incident.source_count > 1 ? 9 : 6.5) + (isSelected ? 3 : 0)
          return (
            <CircleMarker
              key={incident.id}
              ref={(layer) => {
                if (layer) layers.current.set(incident.id, layer)
                else layers.current.delete(incident.id)
              }}
              center={position}
              radius={radius}
              pathOptions={{
                color: isSelected ? '#0f172a' : '#ffffff',
                weight: isSelected ? 3 : 1.5,
                fillColor: color,
                fillOpacity: 0.9,
              }}
              eventHandlers={{ click: () => onSelect(incident.id) }}
            >
              <Tooltip direction="top" offset={[0, -6]}>
                <span className="block max-w-56 whitespace-normal text-xs leading-snug">
                  <strong className="font-semibold">{headlineOf(incident)}</strong>
                  <br />
                  {LABELS[incident.reliability_label] ?? 'Unverified'}
                  {incident.source_count > 1 ? ` · ${incident.source_count} sources` : ''}
                </span>
              </Tooltip>
            </CircleMarker>
          )
        })}
      </Pane>
      <PanToSelected position={selected?.position} />
    </>
  )
}
