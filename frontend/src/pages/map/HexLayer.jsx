import { GeoJSON, Pane } from 'react-leaflet'
import { HEX_RAMP, escapeHtml, featureRange, rampColor, scaleValue } from './mapUtils.js'
import { formatNumber } from '../../utils/format.js'

/** News report density on the H3 grid, shaded in sequential blue by report count. */
export default function HexLayer({ data }) {
  const features = data?.features ?? []
  const range = featureRange(features, 'count')
  const key = `hexes-${features.map((f) => `${f.properties?.h3_cell}:${f.properties?.count}`).join('|')}`

  const style = (feature) => ({
    fillColor: rampColor(HEX_RAMP, scaleValue(feature.properties?.count, range) ?? 0),
    fillOpacity: 0.55,
    color: '#1e40af',
    weight: 1,
  })

  const onEachFeature = (feature, layer) => {
    const p = feature.properties ?? {}
    layer.bindTooltip(
      `<div style="font-size:12px;line-height:1.4"><strong>${escapeHtml(p.name || p.h3_cell)}</strong><br/>` +
        `${escapeHtml(formatNumber(p.count))} news report${p.count === 1 ? '' : 's'}` +
        `${p.top_category ? `<br/>Most common: ${escapeHtml(p.top_category)}` : ''}</div>`,
      { sticky: true },
    )
  }

  return (
    <Pane name="hexes" style={{ zIndex: 430 }}>
      <GeoJSON key={key} data={data} style={style} onEachFeature={onEachFeature} />
    </Pane>
  )
}
