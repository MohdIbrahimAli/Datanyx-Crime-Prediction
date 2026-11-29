import { useMemo } from 'react'
import { getHealth } from '../../api/client.js'
import DataTable from '../../components/DataTable.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { useApi } from '../../hooks/useApi.js'
import { useFilters } from '../../hooks/useFilters.js'
import { Pill } from '../trends/common/ui.jsx'

const KIND_TONE = { Official: 'accent', Geography: 'neutral', News: 'neutral' }

/** [2001..2014, 2017..2022, 2024] -> "2001–2014, 2017–2022, 2024" */
function yearRuns(years) {
  const out = []
  let start = null
  years.forEach((y, i) => {
    if (start === null) start = y
    if (years[i + 1] !== y + 1) {
      out.push(start === y ? `${y}` : `${start}–${y}`)
      start = null
    }
  })
  return out.join(', ')
}

const buildSources = (years) => [
  {
    name: 'NCRB district tables',
    kind: 'Official',
    coverage: years.length ? `${yearRuns(years)}, yearly` : 'Yearly',
    notes: 'Registered cases by district and crime head. Years that are not listed have no official data, and we never fill them.',
  },
  {
    name: 'Telangana district boundaries',
    kind: 'Geography',
    coverage: '10 pre-2016 parent districts',
    notes: 'Polygons used for the map; each district holds one H3 r5 cell. Official counts are matched to these parents.',
  },
  { name: 'The Hindu: Hyderabad', kind: 'News', coverage: 'RSS, daily', notes: 'Region-scoped feed (all stories are local).' },
  { name: 'Times of India: Hyderabad', kind: 'News', coverage: 'RSS, daily', notes: 'Region-scoped feed.' },
  { name: 'The New Indian Express: Telangana', kind: 'News', coverage: 'RSS, daily', notes: 'Region-scoped feed.' },
  { name: 'Telangana Today', kind: 'News', coverage: 'RSS, daily', notes: 'Also carries national and sports news, so stories are filtered for crime and place.' },
  { name: 'Siasat', kind: 'News', coverage: 'RSS, daily', notes: 'Filtered for crime and place.' },
  { name: 'Google News', kind: 'News', coverage: 'Two crime searches for Hyderabad and Telangana', notes: 'Aggregates many publishers; filtered for crime and place.' },
  { name: 'GDELT', kind: 'News', coverage: 'Global event feed', notes: 'Used for wider coverage; filtered to Telangana.' },
]

const COLUMNS = [
  { key: 'name', header: 'Source', className: 'font-medium text-slate-900' },
  { key: 'kind', header: 'Type', render: (r) => <Pill tone={KIND_TONE[r.kind] ?? 'neutral'}>{r.kind}</Pill> },
  { key: 'coverage', header: 'Coverage' },
  { key: 'notes', header: 'Notes', sortable: false, className: 'min-w-64 whitespace-normal' },
]

/** What goes into the system and where each source is limited. */
export default function Sources() {
  const { filters } = useFilters()
  const rows = useMemo(() => buildSources(filters?.official_years ?? []), [filters])
  const { data: health } = useApi((signal) => getHealth(signal), [])
  const basis = health?.official_basis
  return (
    <>
      <DataTable caption="Data sources" columns={COLUMNS} rows={rows} rowKey="name" />
      {basis && (
        <Disclaimer className="mt-2">
          Official category totals currently use the{' '}
          {basis === 'counts_toward_total'
            ? 'counts_toward_total flag from the cleaned NCRB table (parent heads and overlapping tables excluded)'
            : 'provisional rule (IPC/BNS and SLL tables only, parent heads with stored sub-heads dropped)'}
          . Both avoid double counting; the flag is the final rule.
        </Disclaimer>
      )}
    </>
  )
}
