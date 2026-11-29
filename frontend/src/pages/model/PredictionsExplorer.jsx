import { useMemo, useState } from 'react'
import { Check, X } from 'lucide-react'
import { getPredictions } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import DataTable from '../../components/DataTable.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatPercent } from '../../utils/format.js'
import { Segmented } from '../trends/common/ui.jsx'

const SETS = [
  { value: 'all', label: 'All' },
  { value: 'backtest', label: 'Backtest' },
  { value: 'validation', label: 'Validation' },
]

const RISK_CLS = {
  High: 'bg-accent-800 text-white ring-accent-800',
  Medium: 'bg-accent-50 text-accent-800 ring-accent-200',
  Low: 'bg-slate-100 text-slate-700 ring-slate-200',
}
const RiskPill = ({ value }) =>
  value ? (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${RISK_CLS[value] ?? RISK_CLS.Low}`}>{value}</span>
  ) : (
    '—'
  )

const COLUMNS = [
  { key: 'cell_name', header: 'District', className: 'font-medium text-slate-900' },
  { key: 'target_year', header: 'Year', numeric: true },
  { key: 'eval_set', header: 'Set', className: 'capitalize' },
  { key: 'actual', header: 'Actual', render: (r) => <RiskPill value={r.actual} /> },
  { key: 'predicted', header: 'Predicted', render: (r) => <RiskPill value={r.predicted} /> },
  { key: 'p_high', header: 'P(High)', numeric: true, render: (r) => formatPercent(r.p_high === null || r.p_high === undefined ? null : r.p_high * 100) },
  {
    key: 'correct',
    header: 'Correct',
    align: 'center',
    sortValue: (r) => (r.correct ? 1 : 0),
    render: (r) =>
      r.correct ? (
        <span className="inline-flex items-center text-ok-700">
          <Check size={16} aria-hidden="true" />
          <span className="sr-only">Correct</span>
        </span>
      ) : (
        <span className="inline-flex items-center text-slate-400">
          <X size={16} aria-hidden="true" />
          <span className="sr-only">Incorrect</span>
        </span>
      ),
  },
]

/** Row-level out-of-sample predictions for the selected model. For inspection only. */
export default function PredictionsExplorer() {
  const [evalSet, setEvalSet] = useState('all')
  const { data, loading, error, refetch } = useApi((signal) => getPredictions({ eval_set: evalSet === 'all' ? '' : evalSet }, signal), [evalSet])

  const summary = useMemo(() => {
    if (!data?.length) return null
    const right = data.filter((r) => r.correct).length
    return `${right} of ${data.length} predictions correct (${formatPercent((right / data.length) * 100, { digits: 0 })}). A random guess among three classes is right about one time in three.`
  }, [data])

  return (
    <ChartCard
      title="Predictions explorer"
      description="Every out-of-sample prediction the selected model made, next to what actually happened."
      actions={<Segmented label="Evaluation set" value={evalSet} onChange={setEvalSet} options={SETS} />}
    >
      {loading && !data ? (
        <LoadingState label="Loading predictions…" height="min-h-56" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : (
        <>
          {summary && <p className="mb-3 text-sm text-slate-700">{summary}</p>}
          <DataTable
            caption="Out-of-sample predictions by district and year"
            columns={COLUMNS}
            rows={data ?? []}
            rowKey={(r) => `${r.h3_cell}|${r.target_year}|${r.eval_set}`}
            initialSort={{ key: 'target_year', dir: 'desc' }}
            emptyMessage="No predictions for this evaluation set."
          />
        </>
      )}
      <Disclaimer className="mt-3">Predictions are shown to audit the model. They are never presented as live warnings.</Disclaimer>
    </ChartCard>
  )
}
