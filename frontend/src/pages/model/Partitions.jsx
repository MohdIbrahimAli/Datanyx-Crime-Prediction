import ChartCard from '../../components/ChartCard.jsx'
import DataTable from '../../components/DataTable.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatNumber } from '../../utils/format.js'

const num = (key, header) => ({ key, header, numeric: true, sortable: false, render: (r) => formatNumber(r[key]) })

const COLUMNS = [
  { key: 'partition', header: 'Partition', sortable: false, className: 'font-medium capitalize text-slate-900' },
  { key: 'window', header: 'Years', sortable: false },
  num('rows', 'Labelled rows'),
  num('low', 'Low'),
  num('medium', 'Medium'),
  num('high', 'High'),
]

/** Chronological split: train on the past, score on later years. Shows label counts so imbalance is visible. */
export default function Partitions({ partitions }) {
  const empty = (partitions ?? []).filter((p) => !p.rows)
  return (
    <ChartCard
      title="Chronological split"
      description="Each row is a district-year with a Low / Medium / High next-year label. The model only ever sees earlier years than the ones it is scored on."
    >
      <DataTable caption="Train, validation and test partitions" columns={COLUMNS} rows={partitions ?? []} rowKey="partition" emptyMessage="No partition information." />
      {empty.length > 0 && (
        <Disclaimer className="mt-3">
          The {empty.map((p) => p.partition).join(' and ')} partition has no labelled rows yet, so no test-set metrics exist and none are reported. All results on this page are backtest and validation.
        </Disclaimer>
      )}
    </ChartCard>
  )
}
