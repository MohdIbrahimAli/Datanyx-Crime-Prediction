import { useFilters } from '../hooks/useFilters.js'
import PageHeader from '../components/PageHeader.jsx'
import Card from '../components/Card.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import LoadingState from '../components/LoadingState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import UnitTrend from './trends/UnitTrend.jsx'
import SurgeLeaderboard from './trends/SurgeLeaderboard.jsx'
import CategoryMix from './trends/CategoryMix.jsx'
import NewsVsOfficial from './trends/NewsVsOfficial.jsx'

/** Trends: official yearly counts, surge leaderboard, category mix, and a news-vs-official comparison. */
export default function Trends() {
  const { filters, loading, error } = useFilters()

  return (
    <>
      <PageHeader
        title="Trends: official vs live"
        subtitle="Some crimes do not rise gradually, they surge. Official yearly figures show the long arc; live news shows what is being reported now."
      />

      {loading && !filters && (
        <Card>
          <LoadingState label="Loading options…" height="min-h-56" />
        </Card>
      )}
      {error && !filters && (
        <Card>
          <ErrorState message={error} onRetry={() => window.location.reload()} />
        </Card>
      )}

      {filters && (
        <div className="space-y-6">
          <UnitTrend filters={filters} />
          <SurgeLeaderboard filters={filters} />
          <CategoryMix filters={filters} />
          <NewsVsOfficial />
        </div>
      )}

      <div className="mt-10 space-y-1.5 border-t border-slate-200 pt-4">
        <Disclaimer>
          Official figures are NCRB records of registered cases, published once a year. Years with no official figures are left empty and marked on
          the charts, never drawn as zero.
        </Disclaimer>
        <Disclaimer>
          State totals come from the state-level row, not from adding up police units. News reports are a few days of coverage, not a count of crimes.
        </Disclaimer>
      </div>
    </>
  )
}
