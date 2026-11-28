import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getFeatures } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { AXIS_TICK, GRID_STROKE, NEUTRAL, colorAt } from '../trends/common/palette.js'
import { fixed, truncate } from '../trends/common/chartData.js'
import { ChartTooltip, LegendDots, SelectField } from '../trends/common/ui.jsx'
import { useNarrow } from '../trends/common/useNarrow.js'

const SORTS = [
  { value: 'rf_impurity', label: 'Random Forest: impurity importance', name: 'RF impurity' },
  { value: 'xgb_gain', label: 'XGBoost: gain', name: 'XGBoost gain' },
  { value: 'xgb_mean_abs_shap_high', label: 'XGBoost: mean |SHAP| for High risk', name: 'Mean |SHAP| (High)' },
]

/** Top features by the chosen importance measure, coloured by feature group. */
export default function FeatureImportance() {
  const [sort, setSort] = useState('rf_impurity')
  const { data, loading, error, refetch } = useApi((signal) => getFeatures({ top: 15, sort }, signal), [sort])
  const narrow = useNarrow()
  const measure = SORTS.find((s) => s.value === sort)

  const { rows, groups } = useMemo(() => {
    const list = (data ?? []).map((f) => ({ ...f, name: f.label || f.feature, value: f[sort] }))
    const gs = [...new Set(list.map((f) => f.group).filter(Boolean))]
    return {
      rows: list.map((f) => ({ ...f, fill: f.group ? colorAt(gs.indexOf(f.group)) : NEUTRAL })),
      groups: gs,
    }
  }, [data, sort])

  return (
    <ChartCard
      title="What the model looks at"
      description="The 15 features that matter most under the chosen importance measure. Importance shows what the model used, not that it predicts well."
      actions={<SelectField label="Importance measure" value={sort} onChange={setSort} options={SORTS} className="w-full sm:w-72" />}
    >
      {loading && !data ? (
        <LoadingState label="Loading features…" height="min-h-72" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : rows.length ? (
        <>
          <div
            className="w-full"
            style={{ height: rows.length * 30 + 50 }}
            role="img"
            aria-label={`Horizontal bar chart of the top ${rows.length} features by ${measure.name}`}
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 20, bottom: 4, left: 0 }} barCategoryGap="18%">
                <CartesianGrid stroke={GRID_STROKE} horizontal={false} />
                <XAxis type="number" tick={AXIS_TICK} tickLine={false} tickFormatter={(v) => fixed(v, 2)} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={narrow ? 130 : 250}
                  interval={0}
                  tick={{ ...AXIS_TICK, fontSize: narrow ? 10 : 12 }}
                  tickLine={false}
                  tickFormatter={(v) => truncate(v, narrow ? 22 : 40)}
                />
                <Tooltip
                  cursor={{ fill: '#f1f5f9' }}
                  content={
                    <ChartTooltip
                      formatLabel={(l) => l}
                      formatValue={(v) => fixed(v, 4)}
                      renderExtra={(r) => (r.group ? `Group: ${r.group}` : null)}
                    />
                  }
                />
                <Bar dataKey="value" name={measure.name} radius={[0, 3, 3, 0]} isAnimationActive={false}>
                  {rows.map((r) => (
                    <Cell key={r.feature} fill={r.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          {groups.length > 0 && <LegendDots items={groups.map((g, i) => ({ label: g, color: colorAt(i) }))} />}
          <Disclaimer className="mt-3">
            The leakage audit checks that every feature uses only information available before the year being predicted.
          </Disclaimer>
        </>
      ) : (
        <EmptyState title="No feature importances" message="Importances appear once the model outputs are loaded." className="min-h-56" />
      )}
    </ChartCard>
  )
}
