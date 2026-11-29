import { Layers } from 'lucide-react'
import Card from '../../components/Card.jsx'

const selectCls = 'h-8 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-800 shadow-card focus:border-accent-700'

function LayerToggle({ id, label, hint, checked, onChange, status, onRetry }) {
  return (
    <div className="flex min-w-0 items-start gap-2">
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 accent-accent-700"
      />
      <div className="min-w-0">
        <label htmlFor={id} className="text-sm font-medium text-slate-800">{label}</label>
        <p className="text-xs text-slate-500">
          {hint}
          {checked && status?.loading && <span role="status"> · loading…</span>}
          {checked && status?.error && (
            <span role="alert" className="text-danger-700">
              {' '}· could not load.{' '}
              <button type="button" onClick={onRetry} className="font-medium underline">Retry</button>
            </span>
          )}
        </p>
      </div>
    </div>
  )
}

/**
 * Layer toggles above the map. `layers` = {incidents, hexes, districts} booleans; `status` holds
 * {loading, error, retry} for the hex and district fetches.
 */
export default function LayerControls({ layers, onToggle, year, years, onYear, hexStatus, districtStatus }) {
  return (
    <Card as="section" aria-label="Map layers" padded={false} className="p-3 sm:p-4">
      <div className="flex flex-wrap items-start gap-x-6 gap-y-3">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
          <Layers size={14} aria-hidden="true" />
          Layers
        </p>
        <LayerToggle
          id="layer-incidents"
          label="News incidents"
          hint="Coloured by reliability"
          checked={layers.incidents}
          onChange={(v) => onToggle('incidents', v)}
        />
        <LayerToggle
          id="layer-hexes"
          label="Hotspot grid"
          hint="News reports per H3 cell"
          checked={layers.hexes}
          onChange={(v) => onToggle('hexes', v)}
          status={hexStatus}
          onRetry={hexStatus?.retry}
        />
        <div className="min-w-0">
          <LayerToggle
            id="layer-districts"
            label="District totals"
            hint="Official NCRB figures"
            checked={layers.districts}
            onChange={(v) => onToggle('districts', v)}
            status={districtStatus}
            onRetry={districtStatus?.retry}
          />
          {layers.districts && years?.length > 0 && (
            <div className="ml-6 mt-1.5 flex items-center gap-2">
              <label htmlFor="district-year" className="text-xs font-medium text-slate-500">Year</label>
              <select id="district-year" className={selectCls} value={year ?? ''} onChange={(e) => onYear(Number(e.target.value))}>
                {years.map((y) => (
                  <option key={y} value={y}>{y}</option>
                ))}
              </select>
            </div>
          )}
        </div>
      </div>
    </Card>
  )
}
