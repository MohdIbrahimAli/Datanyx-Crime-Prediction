import { useCallback, useMemo, useState } from 'react'
import { Info, SearchX } from 'lucide-react'
import { getIncidents, getMapDistricts, getMapHexes } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import { useFilters } from '../hooks/useFilters.js'
import { EMPTY_FILTERS } from '../utils/filters.js'
import { formatNumber } from '../utils/format.js'
import PageHeader from '../components/PageHeader.jsx'
import Card from '../components/Card.jsx'
import BaseMap from '../components/BaseMap.jsx'
import FilterBar from '../components/FilterBar.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import LoadingState from '../components/LoadingState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import EmptyState from '../components/EmptyState.jsx'
import SummaryStrip from './map/SummaryStrip.jsx'
import LayerControls from './map/LayerControls.jsx'
import MapLegend from './map/MapLegend.jsx'
import IncidentLayer from './map/IncidentLayer.jsx'
import AreaLayer from './map/AreaLayer.jsx'
import HexLayer from './map/HexLayer.jsx'
import DistrictLayer from './map/DistrictLayer.jsx'
import IncidentList from './map/IncidentList.jsx'
import IncidentDrawer from './map/IncidentDrawer.jsx'
import { countByReliability, featureRange, groupAreaIncidents, headLabel, placeIncidents, sortNewest } from './map/mapUtils.js'

const INCIDENT_LIMIT = 500
/** Unverified reports are opt-in: the map leads with what has been corroborated or is plausible. */
const DEFAULT_FILTERS = { ...EMPTY_FILTERS, reliability: ['confirmed', 'likely'] }
const isBlank = (f) => !f.district && !f.category && !f.date_from && !f.date_to && !f.reliability?.length

/** Live safety map: filtered news incidents, hotspot grid and official district totals with a detail panel. */
export default function LiveMap() {
  const [filters, setFilters] = useState(DEFAULT_FILTERS)
  const [layers, setLayers] = useState({ incidents: true, hexes: false, districts: true })
  const [yearChoice, setYearChoice] = useState(null)
  const [selectedId, setSelectedId] = useState(null)

  const { filters: options, loading: optionsLoading } = useFilters()
  const years = useMemo(() => [...(options?.official_years ?? [])].sort((a, b) => b - a), [options])
  const year = yearChoice ?? years[0] ?? null

  const incidents = useApi((signal) => getIncidents({ ...filters, limit: INCIDENT_LIMIT }, signal), [filters])
  const hexes = useApi((signal) => getMapHexes({ source: 'news', category: filters.category }, signal), [filters.category], {
    enabled: layers.hexes,
  })
  const districts = useApi((signal) => getMapDistricts({ year }, signal), [year], {
    enabled: layers.districts && (year !== null || !optionsLoading),
  })

  // The API already drops stories that are not crimes; guard anyway so they are never counted or plotted.
  const rawItems = incidents.data?.items
  const items = useMemo(() => rawItems?.filter((i) => i.is_crime !== false), [rawItems])
  const sorted = useMemo(() => sortNewest(items), [items])
  const placed = useMemo(() => placeIncidents(items), [items])
  const areas = useMemo(() => groupAreaIncidents(items), [items])
  const counts = useMemo(() => countByReliability(items), [items])
  const total = sorted.length

  const districtHead = districts.data?.features?.[0]?.properties?.head
  const districtHeadLabel = headLabel(districtHead, options?.tracked_heads)
  const districtYear = districts.data?.features?.[0]?.properties?.year ?? year
  const districtTitle = `District totals${districtHeadLabel ? `: ${districtHeadLabel}` : ''}${districtYear ? ` (${districtYear})` : ''}`

  const select = useCallback((id) => setSelectedId(id), [])
  const close = useCallback(() => setSelectedId(null), [])
  // FilterBar's Reset clears everything; bring back the default (unverified hidden) unless the user is just unticking the last badge.
  const changeFilters = useCallback(
    (next) => setFilters((prev) => (isBlank(next) && prev.reliability.length !== 1 ? DEFAULT_FILTERS : next)),
    [],
  )
  const unverifiedHidden = filters.reliability.length > 0 && !filters.reliability.includes('unverified')
  const toggleLayer = (name, on) => setLayers((l) => ({ ...l, [name]: on }))

  const firstLoad = incidents.loading && !incidents.data
  const noMatches = !incidents.loading && !incidents.error && sorted.length === 0
  const unplaced = sorted.length - placed.length

  return (
    <>
      <PageHeader
        title="Live safety map"
        subtitle="Crime reports from Telangana news, placed by district, scored for reliability and merged when several outlets cover the same event."
      />

      <FilterBar value={filters} onChange={changeFilters} className="mb-2" />
      {unverifiedHidden && (
        <p className="mb-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
          <Info size={13} className="shrink-0" aria-hidden="true" />
          <span>Unverified reports hidden by default.</span>
          <button
            type="button"
            onClick={() => setFilters((f) => ({ ...f, reliability: [...f.reliability, 'unverified'] }))}
            className="font-medium text-accent-700 hover:underline"
          >
            Include unverified
          </button>
        </p>
      )}
      {!unverifiedHidden && <div className="mb-2" />}

      {incidents.error && !incidents.data ? (
        <Card>
          <ErrorState message={incidents.error} onRetry={incidents.refetch} title="Couldn't load incidents" />
        </Card>
      ) : (
        <div className="space-y-4">
          <SummaryStrip total={total} counts={counts} loading={incidents.loading && !firstLoad} unverifiedHidden={unverifiedHidden} />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_24rem]">
            <div className="min-w-0 space-y-3">
              <LayerControls
                layers={layers}
                onToggle={toggleLayer}
                year={year}
                years={years}
                onYear={setYearChoice}
                hexStatus={{ loading: hexes.loading, error: hexes.error, retry: hexes.refetch }}
                districtStatus={{ loading: districts.loading, error: districts.error, retry: districts.refetch }}
              />

              <div className="relative isolate">
                <BaseMap
                  height="clamp(22rem, 62vh, 38rem)"
                  ariaLabel="Map of crime reports in Telangana. Use the incident list for keyboard access."
                >
                  {layers.districts && districts.data && <DistrictLayer data={districts.data} headName={districtHeadLabel} />}
                  {layers.hexes && hexes.data && <HexLayer data={hexes.data} />}
                  {layers.incidents && (
                    <AreaLayer groups={areas} onDistrict={(district) => setFilters((f) => ({ ...f, district }))} />
                  )}
                  {layers.incidents && <IncidentLayer placed={placed} selectedId={selectedId} onSelect={select} />}
                </BaseMap>

                {firstLoad && (
                  <div className="absolute inset-0 z-[1000] flex items-center justify-center rounded-xl bg-white/70">
                    <LoadingState label="Loading incidents…" />
                  </div>
                )}
                {noMatches && layers.incidents && (
                  <p className="pointer-events-none absolute left-1/2 top-3 z-[1000] flex -translate-x-1/2 items-center gap-1.5 whitespace-nowrap rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-card">
                    <SearchX size={14} aria-hidden="true" />
                    No incidents match these filters
                  </p>
                )}
              </div>

              <MapLegend
                layers={layers}
                hexRange={featureRange(hexes.data?.features, 'count')}
                districtRange={featureRange(districts.data?.features, 'official_value')}
                districtTitle={districtTitle}
              />

              <Disclaimer>
                Dots mark reports that name a locality. Reports located only to a district or police unit are grouped into a
                dashed ring at the area's centre, never drawn as exact spots; click a ring to list them
                {unplaced > 0 ? `; ${formatNumber(unplaced)} ${unplaced === 1 ? 'report has' : 'reports have'} no location and appear only in the list` : ''}
                . News reports are not official crime statistics.
              </Disclaimer>
            </div>

            <div className="min-w-0">
              {selectedId !== null && <IncidentDrawer id={selectedId} onSelect={select} onClose={close} />}

              <Card as="section" aria-label="Incident list" padded={false} className={`overflow-hidden ${selectedId !== null ? 'lg:hidden' : ''}`}>
                <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
                  <h2 className="text-base font-semibold text-slate-900">Incidents</h2>
                  <p className="text-xs text-slate-500">Newest first</p>
                </div>
                <div className="max-h-[30rem] overflow-y-auto lg:max-h-[44rem]">
                  {firstLoad && <LoadingState label="Loading incidents…" height="min-h-48" />}
                  {noMatches && (
                    <EmptyState
                      title="No incidents match"
                      message="Try a wider date range or clear a filter."
                      icon={SearchX}
                      action={
                        <button
                          type="button"
                          onClick={() => setFilters(DEFAULT_FILTERS)}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-card hover:bg-slate-50"
                        >
                          Clear filters
                        </button>
                      }
                    />
                  )}
                  {incidents.error && incidents.data && (
                    <ErrorState message={incidents.error} onRetry={incidents.refetch} />
                  )}
                  {sorted.length > 0 && <IncidentList items={sorted} selectedId={selectedId} onSelect={select} />}
                </div>
              </Card>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
