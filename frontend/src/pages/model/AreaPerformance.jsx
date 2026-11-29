import { useMemo } from 'react'
import { CircleMarker, Tooltip } from 'react-leaflet'
import { getAreaPerformance } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import BaseMap from '../../components/BaseMap.jsx'
import DataTable from '../../components/DataTable.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatNumber } from '../../utils/format.js'
import { fixed } from '../trends/common/chartData.js'

// Sequential blue scale (light -> dark). Not a status colour: lower is not "bad", just lower.
const LOW = [191, 219, 254]
const HIGH = [30, 64, 175]
const rgb = (t) => `rgb(${LOW.map((c, i) => Math.round(c + (HIGH[i] - c) * t)).join(',')})`

const num = (key, header, digits) => ({
  key,
  header,
  numeric: true,
  render: (r) => (digits === 0 ? formatNumber(r[key]) : fixed(r[key], digits)),
})

const COLUMNS = [
  { key: 'cell_name', header: 'District', className: 'font-medium text-slate-900' },
  num('n_predictions', 'Predictions', 0),
  num('accuracy', 'Accuracy', 2),
  num('macro_f1', 'Macro-F1', 3),
  num('high_recall', 'High recall', 2),
  num('high_precision', 'High precision', 2),
  num('false_alerts_per_100', 'False alerts /100', 1),
  num('missed_high', 'Missed High', 0),
]

/** Where the selected model does better or worse, by district cell. */
export default function AreaPerformance() {
  const { data, loading, error, refetch } = useApi((signal) => getAreaPerformance({}, signal), [])

  const { rows, min, max, nMin, nMax } = useMemo(() => {
    const list = (data ?? []).filter((r) => r.lat !== null && r.lat !== undefined && r.lon !== null && r.lon !== undefined)
    const vals = list.map((r) => r.macro_f1).filter((v) => v !== null && v !== undefined)
    const ns = list.map((r) => r.n_predictions).filter((v) => v !== null && v !== undefined)
    return {
      rows: list,
      min: vals.length ? Math.min(...vals) : 0,
      max: vals.length ? Math.max(...vals) : 1,
      nMin: ns.length ? Math.min(...ns) : null,
      nMax: ns.length ? Math.max(...ns) : null,
    }
  }, [data])

  const scale = (v) => (v === null || v === undefined ? 0 : max === min ? 0.5 : (v - min) / (max - min))

  return (
    <ChartCard
      title="Performance by district"
      description="Macro-F1 of the selected model in each district cell. Darker means a higher score."
    >
      {loading && !data ? (
        <LoadingState label="Loading districts…" height="min-h-72" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : data?.length ? (
        <div className="space-y-4">
          <div>
            <BaseMap height="24rem" ariaLabel="Map of model macro-F1 by district cell" scrollWheelZoom={false}>
              {rows.map((r) => (
                <CircleMarker
                  key={r.h3_cell ?? r.cell_name}
                  center={[r.lat, r.lon]}
                  radius={14}
                  pathOptions={{ color: '#1e3a8a', weight: 1.5, fillColor: rgb(scale(r.macro_f1)), fillOpacity: 0.85 }}
                >
                  <Tooltip>
                    <strong>{r.cell_name}</strong>
                    <br />
                    Macro-F1 {fixed(r.macro_f1, 3)} · {formatNumber(r.n_predictions)} predictions
                  </Tooltip>
                </CircleMarker>
              ))}
            </BaseMap>
            <div className="mt-2 flex items-center gap-2 text-xs text-slate-600">
              <span>Macro-F1 {fixed(min, 2)}</span>
              <span
                className="h-2.5 w-32 rounded-full ring-1 ring-slate-200"
                style={{ background: `linear-gradient(to right, ${rgb(0)}, ${rgb(1)})` }}
                aria-hidden="true"
              />
              <span>{fixed(max, 2)}</span>
            </div>
          </div>
          <DataTable caption="Model performance by district" columns={COLUMNS} rows={data} rowKey={(r) => r.h3_cell ?? r.cell_name} initialSort={{ key: 'macro_f1', dir: 'desc' }} />
          {nMin !== null && (
            <Disclaimer>
              Each district is scored on {nMin === nMax ? formatNumber(nMin) : `${formatNumber(nMin)} to ${formatNumber(nMax)}`} predictions, so differences between districts are weak evidence.
            </Disclaimer>
          )}
        </div>
      ) : (
        <EmptyState title="No district results" message="District results appear once the model outputs are loaded." className="min-h-56" />
      )}
    </ChartCard>
  )
}
