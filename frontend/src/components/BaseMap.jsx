import { MapContainer, TileLayer } from 'react-leaflet'
import { TELANGANA_CENTER, TELANGANA_ZOOM } from '../utils/geo.js'


// Esri Light Gray Canvas: keyless, calm civic basemap (CARTO now watermarks keyless requests).
const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas'
const TILES = `${ESRI}/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}`
const LABELS = `${ESRI}/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}`
const ATTRIBUTION = 'Tiles &copy; <a href="https://www.esri.com">Esri</a> &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors'

/**
 * Leaflet map on Esri Light Gray Canvas tiles, framed on Telangana.
 * Props: height (CSS length or number of px; default "28rem"), center, zoom, className,
 * ariaLabel, scrollWheelZoom (default false, so page scrolling never zooms the map), children (react-leaflet layers: GeoJSON, CircleMarker, Popup...).
 * Prefer CircleMarker/GeoJSON layers: default Leaflet marker images are not bundled by Vite.
 * Leaflet CSS is imported globally in index.css.
 */
export default function BaseMap({
  height = '28rem',
  center = TELANGANA_CENTER,
  zoom = TELANGANA_ZOOM,
  className = '',
  ariaLabel = 'Map of Telangana',
  scrollWheelZoom = false,
  children,
}) {
  return (
    <div
      className={`isolate overflow-hidden rounded-xl border border-slate-200 shadow-card ${className}`}
      style={{ height: typeof height === 'number' ? `${height}px` : height }}
      role="region"
      aria-label={ariaLabel}
    >
      <MapContainer center={center} zoom={zoom} scrollWheelZoom={scrollWheelZoom} style={{ height: '100%', width: '100%' }}>
        <TileLayer url={TILES} attribution={ATTRIBUTION} maxZoom={16} />
        {children}
        <TileLayer url={LABELS} maxZoom={16} pane="shadowPane" />
      </MapContainer>
    </div>
  )
}
