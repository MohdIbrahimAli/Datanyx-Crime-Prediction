import Card from '../../components/Card.jsx'
import { DISTRICT_RAMP, HEX_RAMP, RELIABILITY_COLORS, rampGradient } from './mapUtils.js'
import { formatNumber } from '../../utils/format.js'

function Swatch({ color, ring, big }) {
  const size = big ? 'h-4 w-4' : 'h-3 w-3'
  return <span className={`inline-block shrink-0 rounded-full ${size}`} style={{ background: color, boxShadow: ring ? `0 0 0 1.5px #fff, 0 0 0 2.5px ${color}` : undefined }} aria-hidden="true" />
}

function Ramp({ title, stops, low, high }) {
  return (
    <div className="min-w-44">
      <p className="text-xs font-medium text-slate-700">{title}</p>
      <div className="mt-1.5 h-2.5 w-full rounded-full ring-1 ring-inset ring-slate-300" style={{ background: rampGradient(stops) }} aria-hidden="true" />
      <div className="mt-1 flex justify-between text-xs tabular-nums text-slate-500">
        <span>{low}</span>
        <span>{high}</span>
      </div>
    </div>
  )
}

/** Legend for the visible layers. Ranges are the min / max of the data on screen. */
export default function MapLegend({ layers, hexRange, districtRange, districtTitle }) {
  return (
    <Card as="section" aria-label="Map legend" padded={false} className="p-3 sm:p-4">
      <div className="flex flex-wrap gap-x-8 gap-y-4">
        {layers.incidents && (
          <div>
            <p className="text-xs font-medium text-slate-700">News incidents</p>
            <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
              <li className="flex items-center gap-1.5"><Swatch color={RELIABILITY_COLORS.confirmed} />Confirmed</li>
              <li className="flex items-center gap-1.5"><Swatch color={RELIABILITY_COLORS.likely} />Likely</li>
              <li className="flex items-center gap-1.5"><Swatch color={RELIABILITY_COLORS.unverified} />Unverified</li>
            </ul>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
              <Swatch color="#94a3b8" big />
              Larger dot: reported by more than one source
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
              <span aria-hidden="true" className="inline-block size-3.5 rounded-full border border-dashed border-slate-600 bg-slate-200/60" />
              Dashed ring with a number: reports located only to a district or police unit, not exact spots
            </p>
          </div>
        )}
        {layers.hexes && (
          <Ramp
            title="Hotspot grid: reports per cell"
            stops={HEX_RAMP}
            low={hexRange ? formatNumber(hexRange[0]) : '—'}
            high={hexRange ? formatNumber(hexRange[1]) : '—'}
          />
        )}
        {layers.districts && (
          <Ramp
            title={districtTitle}
            stops={DISTRICT_RAMP}
            low={districtRange ? formatNumber(districtRange[0]) : '—'}
            high={districtRange ? formatNumber(districtRange[1]) : '—'}
          />
        )}
        {!layers.incidents && !layers.hexes && !layers.districts && (
          <p className="text-xs text-slate-500">Turn on a layer to see its legend.</p>
        )}
      </div>
    </Card>
  )
}
