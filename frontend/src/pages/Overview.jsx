import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookMarked,
  Calculator,
  Building2,
  CircleCheck,
  CircleHelp,
  Database,
  GitMerge,
  Map as MapIcon,
  MapPin,
  Newspaper,
  Radar,
  Rss,
  ScanSearch,
  Siren,
  TriangleAlert,
} from 'lucide-react'
import { getOfficialReference, getOverview } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import SurgeCard from '../components/SurgeCard.jsx'
import ReliabilityBadge from '../components/ReliabilityBadge.jsx'
import SeverityBadge from '../components/SeverityBadge.jsx'
import CitedBadge from '../components/CitedBadge.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import LoadingState from '../components/LoadingState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import EmptyState from '../components/EmptyState.jsx'
import { formatDate, formatNumber, formatPercent, formatPeriod, formatRelative } from '../utils/format.js'

const STEPS = [
  { icon: Rss, title: 'Collect news', text: 'Telangana crime reports from RSS feeds and GDELT, every day.' },
  { icon: ScanSearch, title: 'Extract what, where, when', text: 'Crime type, place and time pulled from each article.' },
  { icon: GitMerge, title: 'Verify and de-duplicate', text: 'Reports are scored for reliability and merged when several outlets cover one event.' },
  { icon: MapIcon, title: 'Map and compare', text: 'Plotted on a hex grid and compared against official NCRB records.' },
  { icon: Siren, title: 'Alert', text: 'Sharp rises and unusual clusters are flagged for review.' },
]

/** Faint hexagon lattice used as a quiet nod to the H3 grid behind the map. */
function HexPattern() {
  const hex = 'M30 0l26 15v30L30 60 4 45V15z'
  const cells = []
  for (let row = 0; row < 5; row++) {
    for (let col = 0; col < 8; col++) {
      cells.push(<path key={`${row}-${col}`} d={hex} transform={`translate(${col * 52 + (row % 2 ? 26 : 0)} ${row * 45})`} />)
    }
  }
  return (
    <svg
      className="pointer-events-none absolute -right-10 -top-6 h-full w-[34rem] max-w-none text-white opacity-[0.08]"
      viewBox="0 0 440 230"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      aria-hidden="true"
    >
      {cells}
    </svg>
  )
}

const TAGS = {
  cited: { icon: BookMarked, text: 'Cited: Telangana Police half-yearly crime review, 28 Aug 2026', cls: 'border border-dashed border-slate-300 bg-white text-slate-600' },
  computed: { icon: Calculator, text: 'Computed from NCRB data', cls: 'bg-accent-50 text-accent-700 ring-1 ring-inset ring-accent-200' },
}

function Section({ title, kicker, badge, tag, children, id }) {
  const t = tag ? TAGS[tag] : null
  return (
    <section aria-labelledby={id} className="mt-10">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <div>
          {kicker && <p className="text-xs font-semibold uppercase tracking-wide text-accent-700">{kicker}</p>}
          <h2 id={id} className="text-xl font-semibold tracking-tight text-slate-900">{title}</h2>
        </div>
        {t && (
          <p className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${t.cls}`}>
            <t.icon size={12} aria-hidden="true" />
            {t.text}
          </p>
        )}
        {badge && <p className="text-xs font-medium text-slate-500">{badge}</p>}
      </div>
      {children}
    </section>
  )
}

function Hero({ updatedAt }) {
  return (
    <section className="relative overflow-hidden rounded-2xl bg-accent-800 px-5 py-8 text-white shadow-card sm:px-8 sm:py-10 lg:px-10 lg:py-12">
      <HexPattern />
      <div className="relative max-w-3xl">
        <p className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-accent-100 ring-1 ring-inset ring-white/20">
          <Radar size={13} aria-hidden="true" />
          Spatio-temporal pattern detection
          {updatedAt && <span className="hidden text-accent-200 sm:inline">· updated {formatDate(updatedAt)}</span>}
        </p>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl">Telangana Crime Early-Warning</h1>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-accent-100 sm:text-lg">
          Turns news into a live, verified crime map for Telangana, and flags surges early.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to="/map"
            className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-accent-800 shadow-card hover:bg-accent-50 focus-visible:outline-white"
          >
            <MapIcon size={16} aria-hidden="true" />
            Open live map
          </Link>
          <Link
            to="/alerts"
            className="inline-flex items-center gap-2 rounded-lg bg-white/10 px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-inset ring-white/30 hover:bg-white/20 focus-visible:outline-white"
          >
            <Siren size={16} aria-hidden="true" />
            See alerts
          </Link>
        </div>
      </div>
    </section>
  )
}

const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const showValue = (v) => (isNum(v) ? formatNumber(v) : v === null || v === undefined || v === '' ? '—' : v)

// The four figures quoted in problem statement 1702 lead the strip; the rest sit behind "Show all".
const FEATURED_REFERENCE = ['organised_crime|Telangana', 'narcotics|Telangana', 'narcotics|Cyberabad', 'narcotics|Warangal']
const refKey = (it) => `${it.metric}|${it.area}`
const metricLabel = (metric) => {
  const text = String(metric ?? '').replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

function periodText(from, to) {
  if (from && to && from !== to) return `${from} to ${to}`
  return from || to || ''
}

/** Figures quoted from an external source. Dashed, neutral styling: visibly "cited", never "computed". */
function ReferenceStrip() {
  const { data: items, loading, error } = useApi((signal) => getOfficialReference(signal), [])
  const [showAll, setShowAll] = useState(false)
  if (loading && !items) return null
  if (error || !items?.length) {
    return (
      <Section id="problem" kicker="The problem" title="Why early warning matters" tag="cited">
        <div className="rounded-xl border border-dashed border-slate-300 bg-white">
          <EmptyState
            title="Reference figures not available yet"
            message="Cited figures appear here once the reference file with its sources is loaded."
            className="min-h-24 py-5"
          />
        </div>
      </Section>
    )
  }
  const featured = FEATURED_REFERENCE.map((k) => items.find((it) => refKey(it) === k)).filter(Boolean)
  const rest = items.filter((it) => !FEATURED_REFERENCE.includes(refKey(it)))
  const lead = featured.length ? featured : items.slice(0, 4)
  const visible = showAll ? [...lead, ...(featured.length ? rest : items.slice(4))] : lead
  const hiddenCount = items.length - lead.length
  return (
    <Section id="problem" kicker="The problem" title="Why early warning matters" tag="cited">
      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {visible.map((it) => (
          <li
            key={`${it.metric}-${it.area}-${it.period_from}-${it.period_to}`}
            className="flex flex-col rounded-xl border border-dashed border-slate-300 bg-white/60 p-4"
          >
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              {metricLabel(it.metric)}
              {it.area ? ` · ${it.area}` : ''}
            </p>
            {!isNum(it.value_from) && !isNum(it.value_to) && isNum(it.change_pct) ? (
              <p className="mt-2 text-2xl font-semibold tabular-nums text-slate-800">
                {formatPercent(it.change_pct, { signed: true, digits: 2 })}
                <span className="ml-2 text-xs font-normal text-slate-500">counts not published</span>
              </p>
            ) : (
              <p className="mt-2 flex flex-wrap items-baseline gap-x-2 text-2xl font-semibold tabular-nums text-slate-800">
                <span>{showValue(it.value_from)}</span>
                <span className="text-base text-slate-400" aria-label="to">→</span>
                <span>{showValue(it.value_to)}</span>
              </p>
            )}
            <p className="mt-0.5 text-xs tabular-nums text-slate-500">
              {periodText(it.period_from, it.period_to)}
              {isNum(it.change_pct) && <span className="font-medium text-slate-700"> · {formatPercent(it.change_pct, { signed: true, digits: 2 })}</span>}
            </p>
            {it.note && <p className="mt-2 text-xs leading-relaxed text-slate-500">{it.note}</p>}
            <div className="mt-auto pt-3">
              <CitedBadge source={it.source_name} url={it.source_url} />
            </div>
          </li>
        ))}
      </ul>
      {hiddenCount > 0 && (
        <button
          type="button"
          onClick={() => setShowAll((v) => !v)}
          aria-expanded={showAll}
          className="mt-3 text-sm font-medium text-accent-700 hover:underline focus-visible:outline-2 focus-visible:outline-accent-700"
        >
          {showAll ? 'Show fewer cited figures' : `Show all ${items.length} cited figures`}
        </button>
      )}
      <Disclaimer className="mt-2">Quoted from the sources shown. These are not computed by this system.</Disclaimer>
    </Section>
  )
}

function SurgeSection({ surges }) {
  return (
    <Section id="surges" kicker="What our data shows" title="Where official counts have surged" tag="computed">
      {surges?.length ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {surges.map((s) => (
            <SurgeCard
              key={`${s.label}-${s.from_year}-${s.to_year}`}
              label={s.label}
              fromYear={s.from_year}
              fromValue={s.from_value}
              toYear={s.to_year}
              toValue={s.to_value}
              changePct={s.change_pct}
            />
          ))}
        </div>
      ) : (
        <Card><EmptyState title="No surges to show" message="Surge figures appear once official records are loaded." className="min-h-28" /></Card>
      )}
    </Section>
  )
}

function KpiSection({ kpis }) {
  const k = kpis ?? {}
  return (
    <Section id="kpis" kicker="Coverage" title="Live data at a glance">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <KpiCard label="News incidents" value={formatNumber(k.news_incidents)} sublabel="Crime reports collected" icon={Newspaper} tone="accent" />
        <KpiCard label="Geolocated" value={formatNumber(k.geolocated)} sublabel="Placed on the map" icon={MapPin} tone="accent" />
        <KpiCard label="Confirmed" value={formatNumber(k.confirmed)} sublabel="Corroborated, established source" icon={CircleCheck} tone="ok" />
        <KpiCard label="Likely" value={formatNumber(k.likely)} sublabel="Plausible, awaiting corroboration" icon={CircleHelp} tone="warn" />
        <KpiCard label="Unverified" value={formatNumber(k.unverified)} sublabel="Single or weak source" icon={TriangleAlert} tone="danger" />
        <KpiCard
          label="Active alerts"
          value={formatNumber(k.active_alerts)}
          sublabel={`${formatNumber(k.high_alerts)} high severity`}
          icon={Siren}
          tone={k.high_alerts > 0 ? 'danger' : 'neutral'}
        />
        <KpiCard label="Publishers" value={formatNumber(k.publishers)} sublabel="Distinct news sources" icon={Building2} />
        <KpiCard
          label="Official records"
          value={formatNumber(k.official_records)}
          sublabel={k.official_year_span ? `NCRB, ${k.official_year_span}` : 'NCRB'}
          icon={Database}
        />
      </div>
    </Section>
  )
}

function ListHeader({ title, to, linkLabel }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-2">
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <Link to={to} className="inline-flex items-center gap-1 text-sm font-medium text-accent-700 hover:underline">
        {linkLabel}
        <ArrowRight size={14} aria-hidden="true" />
      </Link>
    </div>
  )
}

function LatestLists({ alerts, incidents }) {
  return (
    <div className="mt-10 grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Card as="section" aria-label="Latest alerts">
        <ListHeader title="Latest alerts" to="/alerts" linkLabel="All alerts" />
        {alerts?.length ? (
          <ul className="divide-y divide-slate-100">
            {alerts.map((a) => (
              <li key={a.id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <SeverityBadge severity={a.severity} />
                  <span className="text-xs text-slate-500 tabular-nums">{formatPeriod(a.period)}</span>
                </div>
                <p className="mt-1.5 text-sm leading-snug text-slate-800">{a.message}</p>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title="No active alerts" message="Nothing unusual has been flagged." className="min-h-32" />
        )}
      </Card>

      <Card as="section" aria-label="Latest incidents">
        <ListHeader title="Latest incidents" to="/map" linkLabel="Open map" />
        {incidents?.length ? (
          <ul className="divide-y divide-slate-100">
            {incidents.map((i) => (
              <li key={i.id} className="py-3 first:pt-0 last:pb-0">
                <p className="text-sm font-medium leading-snug text-slate-900">
                  {i.url ? (
                    <a href={i.url} target="_blank" rel="noreferrer noopener" className="hover:text-accent-700 hover:underline">{i.title}</a>
                  ) : (
                    i.title
                  )}
                </p>
                <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                  <ReliabilityBadge label={i.reliability_label} score={i.reliability_score} />
                  {i.publisher && <span>{i.publisher}</span>}
                  {i.district && (
                    <span className="inline-flex items-center gap-0.5">
                      <MapPin size={11} aria-hidden="true" />
                      {i.district}
                    </span>
                  )}
                  <span>{formatRelative(i.occurred_at)}</span>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title="No incidents yet" message="New reports will appear here as they are collected." className="min-h-32" />
        )}
      </Card>
    </div>
  )
}

function HowItWorks() {
  return (
    <Section id="how" kicker="How it works" title="From headline to alert in five steps">
      <ol className="grid grid-cols-1 gap-3 lg:grid-cols-5 lg:gap-0">
        {STEPS.map(({ icon: Icon, title, text }, idx) => (
          <li key={title} className="relative flex gap-4 lg:flex-col lg:gap-0 lg:pr-4">
            <div className="flex flex-col items-center lg:flex-row lg:items-center">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-accent-200 bg-accent-50 text-accent-700" aria-hidden="true">
                <Icon size={20} />
              </span>
              {idx < STEPS.length - 1 && (
                <span className="mt-2 h-full w-px flex-1 bg-slate-200 lg:ml-3 lg:mt-0 lg:h-px lg:w-auto" aria-hidden="true" />
              )}
            </div>
            <div className="pb-4 lg:pb-0 lg:pt-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Step {idx + 1}</p>
              <h3 className="mt-0.5 text-sm font-semibold text-slate-900">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-slate-600">{text}</p>
            </div>
          </li>
        ))}
      </ol>
    </Section>
  )
}

/** Landing page: hero, problem, computed surges, KPIs, latest alerts and incidents, process flow. */
export default function Overview() {
  const { data, loading, error, refetch } = useApi((signal) => getOverview(signal), [])

  return (
    <>
      <Hero updatedAt={data?.updated_at} />

      <ReferenceStrip />

      {loading && !data && (
        <Card className="mt-8">
          <LoadingState label="Loading the latest figures…" height="min-h-56" />
        </Card>
      )}

      {error && !data && (
        <Card className="mt-8">
          <ErrorState message={error} onRetry={refetch} />
        </Card>
      )}

      {data && (
        <>
          
          <SurgeSection surges={data.surges} />
          <KpiSection kpis={data.kpis} />
          <LatestLists alerts={data.latest_alerts} incidents={data.latest_incidents} />
        </>
      )}

      <HowItWorks />

      <Disclaimer className="mt-10 border-t border-slate-200 pt-4">
        News-derived incidents are reports, not verified crime statistics. Official counts come from NCRB records and are shown
        separately. Risk-model output is for research and is never presented as a live warning.
      </Disclaimer>
    </>
  )
}
