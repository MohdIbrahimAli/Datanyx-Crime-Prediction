import { GeoJSON, Pane } from 'react-leaflet'
import { DISTRICT_RAMP, NO_DATA_FILL, escapeHtml, featureRange, rampColor, scaleValue } from './mapUtils.js'
import { formatNumber } from '../../utils/format.js'

/** Official district totals as a choropleth. `headName` is the readable label of the crime head shown. */
export default function DistrictLayer({ data, headName }) {
  const features = data?.features ?? []
  const range = featureRange(features, 'official_value')
  // react-leaflet's GeoJSON does not redraw when `data` changes, so the key carries the data identity.
  const key = `districts-${features.map((f) => `${f.properties?.district}:${f.properties?.official_value}`).join('|')}`

  const style = (feature) => {
    const t = scaleValue(feature.properties?.official_value, range)
    return {
      fillColor: t === null ? NO_DATA_FILL : rampColor(DISTRICT_RAMP, t),
      fillOpacity: 0.7,
      color: '#64748b',
      weight: 1,
    }
  }

  const onEachFeature = (feature, layer) => {
    const p = feature.properties ?? {}
    const head = headName || p.head
    layer.bindTooltip(
      `<div style="font-size:12px;line-height:1.4"><strong>${escapeHtml(p.district)}</strong><br/>` +
        `${escapeHtml(head)}${p.year ? ` (${escapeHtml(p.year)})` : ''}: <strong>${escapeHtml(formatNumber(p.official_value))}</strong><br/>` +
        `News reports: ${escapeHtml(formatNumber(p.news_count))}<br/>` +
        `Alerts: ${escapeHtml(formatNumber(p.alert_count))}</div>`,
      { sticky: true },
    )
    layer.on({
      mouseover: () => layer.setStyle({ weight: 2.5, color: '#1d4ed8' }),
      mouseout: () => layer.setStyle({ weight: 1, color: '#64748b' }),
    })
  }

  return (
    <Pane name="districts" style={{ zIndex: 410 }}>
      <GeoJSON key={key} data={data} style={style} onEachFeature={onEachFeature} />
    </Pane>
  )
}
