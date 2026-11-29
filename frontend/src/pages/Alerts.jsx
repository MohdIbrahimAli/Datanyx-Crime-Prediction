import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { BellOff, Gauge, Newspaper, Siren, TriangleAlert } from 'lucide-react'
import { getAlerts, getWatchZones } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import { useFilters } from '../hooks/useFilters.js'
import { formatNumber } from '../utils/format.js'
import PageHeader from '../components/PageHeader.jsx'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import LoadingState from '../components/LoadingState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import EmptyState from '../components/EmptyState.jsx'
import AlertFilters from './alerts/AlertFilters.jsx'
import AlertCard from './alerts/AlertCard.jsx'
import AlertMap from './alerts/AlertMap.jsx'
import WatchZones from './alerts/WatchZones.jsx'
import { CURRENT, EMPTY_ALERT_FILTERS, SEVERITY_COLORS, periodYear } from './alerts/alertUtils.js'

const PAGE_SIZE = 8
const ALERT_LIMIT = 1000

function MapKey() {
  return (
    <ul className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600" aria-label="Map key">
      <li className="flex items-center gap-1.5">
        <span className="inline-block h-3 w-3 rounded-full opacity-70" style={{ background: SEVERITY_COLORS.high }} aria-hidden="true" />
        High
      </li>
      <li className="flex items-center gap-1.5">
        <span className="inline-block h-3 w-3 rounded-full opacity-70" style={{ background: SEVERITY_COLORS.medium }} aria-hidden="true" />
        Medium
      </li>
      <li className="text-slate-500">Larger circle: bigger rise</li>
    </ul>
  )
}

/** Alerts & watch zones: KPI row, filters, alert feed, alert map, and follow-a-district panel. */
export default function Alerts() {
  const [chosen, setFilters] = useState(EMPTY_ALERT_FILTERS)
  const [shown, setShown] = useState({ key: '', count: PAGE_SIZE })

  const { filters: options } = useFilters()

  // Unfiltered set drives the KPI row and the year options; the filtered set drives the feed and map.
  const all = useApi((signal) => getAlerts({ limit: ALERT_LIMIT }, signal), [])
  const zones = useApi((signal) => getWatchZones(signal), [])

  const allItems = all.data?.items
  const kpis = useMemo(() => {
    const list = allItems ?? []
    return {
      total: list.length,
      high: list.filter((a) => a.severity === 'high').length,
      medium: list.filter((a) => a.severity === 'medium').length,
      news: list.filter((a) => a.kind === 'news_volume').length,
    }
  }, [allItems])

  const years = useMemo(() => {
    const set = new Set((allItems ?? []).map((a) => periodYear(a.period)).filter((y) => y !== null))
    return [...set].sort((a, b) => b - a)
  }, [allItems])

  // Default view is "current": the latest official year plus live news alerts. '' is the explicit "All years".
  const latestOfficial = useMemo(() => Math.max(...(options?.official_years ?? []), -Infinity), [options])
  const defaultYear = CURRENT
  const filters = useMemo(
    () => ({ ...chosen, year: chosen.year ?? defaultYear }),
    [chosen, defaultYear],
  )
  const filterKey = JSON.stringify(filters)
  const anyFilter = Boolean(filters.severity || filters.kind || filters.year || filters.watchedOnly)
  const count = shown.key === filterKey ? shown.count : PAGE_SIZE

  const filtered = useApi(
    (signal) =>
      getAlerts(
        {
          severity: filters.severity,
          kind: filters.kind,
          year: filters.year === CURRENT ? undefined : filters.year,
          watched_only: filters.watchedOnly ? true : undefined,
          limit: ALERT_LIMIT,
        },
        signal,
      ),
    [filters],
    { enabled: anyFilter },
  )

  const view = anyFilter ? filtered : all
  const items = useMemo(() => {
    const list = view.data?.items ?? []
    if (filters.year !== CURRENT) return list
    return list.filter((a) => a.kind === 'news_volume' || periodYear(a.period) === latestOfficial)
  }, [view.data, filters.year, latestOfficial])

  const refreshAfterZoneChange = () => {
    zones.refetch()
    all.refetch()
    filtered.refetch()
  }

  const firstLoad = view.loading && !view.data
  const updating = view.loading && Boolean(view.data)
  const visibleItems = items.slice(0, count)
  const remaining = items.length - visibleItems.length

  return (
    <>
      <PageHeader
        title="Alerts & watch zones"
        subtitle="Sharp rises in official crime counts and unusual bursts of news reports, flagged for review. Follow a district to track what matters to you."
      />

      <section aria-label="Alert totals" className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <KpiCard label="Total alerts" value={formatNumber(kpis.total)} sublabel="Across all years" icon={Siren} tone="accent" />
        <KpiCard label="High severity" value={formatNumber(kpis.high)} sublabel="Doubled, 50+ cases and well above the 3-year trend" icon={TriangleAlert} tone={kpis.high > 0 ? 'danger' : 'neutral'} />
        <KpiCard label="Medium severity" value={formatNumber(kpis.medium)} sublabel="Rise of 50%+, below high" icon={Gauge} tone={kpis.medium > 0 ? 'warn' : 'neutral'} />
        <KpiCard label="News-volume alerts" value={formatNumber(kpis.news)} sublabel="Unusual weekly report counts" icon={Newspaper} tone="accent" />
      </section>

      <div className="mt-6">
        <AlertFilters value={filters} onChange={setFilters} years={years} defaultYear={defaultYear} />
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_24rem] lg:items-start">
        <section aria-labelledby="feed-heading" className="min-w-0">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
            <h2 id="feed-heading" className="text-xl font-semibold tracking-tight text-slate-900">Alert feed</h2>
            <p className="text-xs font-medium text-slate-500" role="status">
              {updating ? 'Updating…' : view.data ? `Showing ${formatNumber(visibleItems.length)} of ${formatNumber(items.length)}` : ''}
            </p>
          </div>

          {firstLoad && (
            <Card>
              <LoadingState label="Loading alerts…" height="min-h-56" />
            </Card>
          )}
          {view.error && !view.data && (
            <Card>
              <ErrorState message={view.error} onRetry={view.refetch} title="Couldn't load alerts" />
            </Card>
          )}
          {view.data && items.length === 0 && (
            <Card>
              <EmptyState
                title="No alerts match"
                message={
                  filters.watchedOnly
                    ? 'None of your watch zones have alerts for these filters. Add a zone, or switch off "Only my watch zones".'
                    : 'Nothing unusual was flagged for these filters.'
                }
                icon={BellOff}
                action={
                  anyFilter ? (
                    <button
                      type="button"
                      onClick={() => setFilters(EMPTY_ALERT_FILTERS)}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-card hover:bg-slate-50"
                    >
                      Reset filters
                    </button>
                  ) : null
                }
              />
            </Card>
          )}
          {items.length > 0 && (
            <ul className="space-y-3">
              {visibleItems.map((a) => (
                <li key={a.id}>
                  <AlertCard alert={a} />
                </li>
              ))}
            </ul>
          )}
          {remaining > 0 && (
            <div className="mt-4 text-center">
              <button
                type="button"
                onClick={() => setShown({ key: filterKey, count: count + PAGE_SIZE })}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-card hover:bg-slate-50"
              >
                {`Show more (${formatNumber(remaining)} left)`}
              </button>
            </div>
          )}
        </section>

        <div className="min-w-0 space-y-4">
          <Card as="section" aria-labelledby="alert-map-heading">
            <h2 id="alert-map-heading" className="mb-3 text-base font-semibold text-slate-900">Where alerts are</h2>
            <AlertMap alerts={items} />
            <MapKey />
            <Disclaimer className="mt-2">Markers sit at the centre of the police unit or district, not at an exact address.</Disclaimer>
          </Card>

          <WatchZones
            zones={zones}
            districts={options?.districts ?? []}
            categories={options?.news_categories ?? options?.categories ?? []}
            onChanged={refreshAfterZoneChange}
          />
        </div>
      </div>

      <Disclaimer className="mt-8 border-t border-slate-200 pt-4">
        <span>
          How alerts work (v0 rules): an official surge is a rise of at least 50% and at least 20 cases compared with the previous year, rated high when it has at least doubled, reached 50+ cases and sits 3+ standard deviations above the prior 3-year mean;
          a news-volume alert needs at least 3 reports in 7 days and at least twice the district&apos;s usual weekly volume. Alerts are
          prompts for review, not confirmed trends.{' '}
          <Link to="/methodology" className="font-medium text-accent-700 hover:underline">Read the methodology</Link>.
        </span>
      </Disclaimer>
    </>
  )
}
