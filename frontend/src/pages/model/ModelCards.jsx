import Card from '../../components/Card.jsx'
import { formatNumber } from '../../utils/format.js'
import { fixed } from '../trends/common/chartData.js'
import { Pill } from '../trends/common/ui.jsx'

const METRICS = [
  { key: 'pooled_macro_auc', label: 'Macro AUC', hint: '0.5 = chance', fmt: (v) => fixed(v, 3) },
  { key: 'pooled_macro_f1', label: 'Macro-F1', hint: 'pooled out-of-sample', fmt: (v) => fixed(v, 3) },
  { key: 'pooled_high_recall', label: 'High-risk recall', hint: 'share of High found', fmt: (v) => fixed(v, 2) },
  { key: 'pooled_high_precision', label: 'High-risk precision', hint: 'share of High calls right', fmt: (v) => fixed(v, 2) },
  { key: 'false_alerts_per_100', label: 'False alerts per 100', hint: 'predictions', fmt: (v) => fixed(v, 1) },
  { key: 'missed_high', label: 'Missed High', hint: 'district-years', fmt: (v) => formatNumber(v) },
]

const PARAM_LABELS = {
  n_estimators: 'Trees',
  max_depth: 'Max depth',
  min_samples_split: 'Min samples to split',
  min_samples_leaf: 'Min samples per leaf',
  max_features: 'Max features',
  class_weight: 'Class weight',
  learning_rate: 'Learning rate',
  subsample: 'Subsample',
  colsample_bytree: 'Column sample',
  min_child_weight: 'Min child weight',
  reg_alpha: 'L1 penalty',
  reg_lambda: 'L2 penalty',
  balanced_weights: 'Balanced weights',
  trees: 'Trees (final)',
}

const paramValue = (v) => {
  if (v === null || v === undefined) return 'none'
  if (typeof v === 'boolean') return v ? 'yes' : 'no'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

function ModelCard({ model }) {
  const params = Object.entries(model.params ?? {})
  const metrics = model.metrics ?? {}
  return (
    <Card as="article" aria-label={`${model.label} summary`} className={model.selected ? 'ring-1 ring-accent-200' : ''}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-slate-900">{model.label}</h3>
        {model.selected ? <Pill tone="accent">Selected model</Pill> : <Pill>Not selected</Pill>}
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        {METRICS.map((m) => (
          <div key={m.key}>
            <dt className="text-xs font-medium text-slate-500">{m.label}</dt>
            <dd className="mt-0.5 text-xl font-semibold tabular-nums text-slate-900">{m.fmt(metrics[m.key])}</dd>
            <p className="text-[11px] text-slate-400">{m.hint}</p>
          </div>
        ))}
      </dl>

      {params.length > 0 && (
        <details className="mt-4 border-t border-slate-100 pt-3">
          <summary className="cursor-pointer text-sm font-medium text-accent-700 hover:underline">Key parameters ({params.length})</summary>
          <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
            {params.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3 border-b border-slate-50 py-1">
                <dt className="text-slate-500">{PARAM_LABELS[k] ?? k.replaceAll('_', ' ')}</dt>
                <dd className="font-mono text-[13px] text-slate-800">{paramValue(v)}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </Card>
  )
}

/** One card per model with pooled out-of-sample metrics and its tuned parameters. */
export default function ModelCards({ models }) {
  if (!models?.length) return null
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {models.map((m) => (
        <ModelCard key={m.name} model={m} />
      ))}
    </div>
  )
}
