import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import ChartCard from '../../components/ChartCard.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import { formatNumber } from '../../utils/format.js'
import { AXIS_TICK, CATEGORICAL, GRID_STROKE, NEUTRAL } from '../trends/common/palette.js'
import { fixed } from '../trends/common/chartData.js'
import { ChartTooltip, LegendDots, Pill, Segmented } from '../trends/common/ui.jsx'
import { useNarrow } from '../trends/common/useNarrow.js'

const SET_ORDER = ['backtest', 'validation', 'backtest+validation']
const SET_LABELS = { backtest: 'Backtest', validation: 'Validation', 'backtest+validation': 'Backtest + validation' }
const SET_NOTES = {
  backtest: 'Backtest: earlier out-of-sample years, each scored by a model trained only on years before it.',
  validation: 'Validation: a later held-out year. With so few rows, treat these numbers as anecdotal.',
  'backtest+validation': 'Pooled: backtest and validation together. Baselines are scored on each set separately, so they appear on the other tabs.',
}

const isBaseline = (name) => /^baseline/i.test(name)
const shortName = (name) => name.replace(/^baseline:\s*/i, '')

const MODEL_COLORS = { 'Random Forest': CATEGORICAL[0], XGBoost: CATEGORICAL[2] }
const colorFor = (name) => (isBaseline(name) ? NEUTRAL : (MODEL_COLORS[name] ?? CATEGORICAL[1]))

const COLUMNS = [
  { key: 'n', header: 'Rows', digits: 0 },
  { key: 'accuracy', header: 'Accuracy' },
  { key: 'balanced_accuracy', header: 'Balanced acc.' },
  { key: 'macro_f1', header: 'Macro-F1' },
  { key: 'cohen_kappa', header: 'κ' },
  { key: 'mcc', header: 'MCC' },
]

/** Out-of-sample metrics for the models next to simple baselines, by evaluation set. */
export default function MetricComparison({ evalTable, selectedLabel }) {
  const sets = useMemo(() => {
    const present = [...new Set((evalTable ?? []).map((r) => r.eval_set))]
    return [...SET_ORDER.filter((s) => present.includes(s)), ...present.filter((s) => !SET_ORDER.includes(s))]
  }, [evalTable])
  const [chosen, setChosen] = useState('backtest')
  const evalSet = sets.includes(chosen) ? chosen : sets[0]
  const narrow = useNarrow()

  const rows = useMemo(() => (evalTable ?? []).filter((r) => r.eval_set === evalSet), [evalTable, evalSet])
  const selectedRow = rows.find((r) => r.model === selectedLabel)
  const baselines = rows.filter((r) => isBaseline(r.model))
  const bestBaseline = baselines.reduce((best, r) => (best === null || r.macro_f1 > best.macro_f1 ? r : best), null)

  if (!sets.length) {
    return (
      <ChartCard title="Metric comparison">
        <EmptyState title="No evaluation metrics" message="Metrics appear once the model outputs are loaded." className="min-h-40" />
      </ChartCard>
    )
  }

  const chartRows = rows.map((r) => ({ name: shortName(r.model), macro_f1: r.macro_f1, fill: colorFor(r.model) }))

  return (
    <ChartCard
      title="Metric comparison"
      description="Every number is out-of-sample. Baselines are simple rules (repeat last year's label, majority class and so on) that a useful model has to beat."
      actions={<Segmented label="Evaluation set" value={evalSet} onChange={setChosen} options={sets.map((s) => ({ value: s, label: SET_LABELS[s] ?? s }))} />}
    >
      <p className="mb-4 text-sm text-slate-600">{SET_NOTES[evalSet]}</p>

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">Classification metrics for {SET_LABELS[evalSet] ?? evalSet}</caption>
          <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="whitespace-nowrap border-b border-slate-200 px-3 py-2 text-left">Model</th>
              {COLUMNS.map((c) => (
                <th key={c.key} scope="col" className="whitespace-nowrap border-b border-slate-200 px-3 py-2 text-right">{c.header}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((r) => {
              const selected = r.model === selectedLabel
              const base = isBaseline(r.model)
              return (
                <tr key={r.model} className={selected ? 'bg-accent-50 font-medium' : base ? 'bg-slate-50/60 text-slate-600' : 'bg-white'}>
                  <th scope="row" className={`whitespace-nowrap px-3 py-2 text-left font-medium ${selected ? 'border-l-4 border-accent-600 text-accent-900' : 'border-l-4 border-transparent text-slate-900'}`}>
                    <span className="inline-flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: colorFor(r.model) }} aria-hidden="true" />
                      {shortName(r.model)}
                      {selected && <Pill tone="accent">Selected</Pill>}
                      {base && <Pill>Baseline</Pill>}
                    </span>
                  </th>
                  {COLUMNS.map((c) => (
                    <td key={c.key} className="px-3 py-2 text-right tabular-nums">
                      {c.digits === 0 ? formatNumber(r[c.key]) : fixed(r[c.key], c.digits ?? 3)}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <Disclaimer className="mt-2">κ (Cohen's kappa) and MCC are 0 for a random guess, so values near zero mean no skill beyond chance.</Disclaimer>

      <h3 className="mb-1 mt-6 text-sm font-semibold text-slate-900">Macro-F1: models vs baselines</h3>
      <div
        className="w-full"
        style={{ height: chartRows.length * 40 + 50 }}
        role="img"
        aria-label={`Bar chart of macro-F1 for each model and baseline on ${SET_LABELS[evalSet] ?? evalSet}`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartRows} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 0 }} barCategoryGap="22%">
            <CartesianGrid stroke={GRID_STROKE} horizontal={false} />
            <XAxis type="number" domain={[0, 1]} tick={AXIS_TICK} tickLine={false} tickFormatter={(v) => fixed(v, 1)} />
            <YAxis type="category" dataKey="name" width={narrow ? 104 : 140} tick={{ ...AXIS_TICK, fontSize: narrow ? 11 : 12 }} tickLine={false} />
            <Tooltip cursor={{ fill: '#f1f5f9' }} content={<ChartTooltip formatValue={(v) => fixed(v, 3)} />} />
            <Bar dataKey="macro_f1" name="Macro-F1" radius={[0, 3, 3, 0]} isAnimationActive={false}>
              {chartRows.map((r) => (
                <Cell key={r.name} fill={r.fill} />
              ))}
              <LabelList dataKey="macro_f1" position="right" formatter={(v) => fixed(v, 3)} style={{ fontSize: 12, fill: '#334155' }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <LegendDots items={[{ label: 'Random Forest', color: MODEL_COLORS['Random Forest'] }, { label: 'XGBoost', color: MODEL_COLORS.XGBoost }, { label: 'Baseline rule', color: NEUTRAL }]} />
      {selectedRow && bestBaseline && (
        <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
          On this set the selected {selectedLabel} scores macro-F1 {fixed(selectedRow.macro_f1)}; the best simple baseline ({shortName(bestBaseline.model)}) scores{' '}
          {fixed(bestBaseline.macro_f1)}.{' '}
          {selectedRow.macro_f1 > bestBaseline.macro_f1 + 0.02
            ? 'The model is ahead by a small margin on very few rows.'
            : selectedRow.macro_f1 >= bestBaseline.macro_f1 - 0.02
              ? 'That is on par with the baseline, so the model shows no measurable skill yet.'
              : 'The baseline does better than the model here.'}
        </p>
      )}
    </ChartCard>
  )
}
