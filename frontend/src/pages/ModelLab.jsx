import { getModels } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import PageHeader from '../components/PageHeader.jsx'
import Card from '../components/Card.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import LoadingState from '../components/LoadingState.jsx'
import ErrorState from '../components/ErrorState.jsx'
import ArtifactGallery from './trends/common/Gallery.jsx'
import { Section } from './trends/common/ui.jsx'
import VerdictPanel from './model/VerdictPanel.jsx'
import MetricComparison from './model/MetricComparison.jsx'
import ModelCards from './model/ModelCards.jsx'
import Partitions from './model/Partitions.jsx'
import FeatureImportance from './model/FeatureImportance.jsx'
import AreaPerformance from './model/AreaPerformance.jsx'
import PredictionsExplorer from './model/PredictionsExplorer.jsx'

/** Model Lab: next-year district risk classification, shown with baselines and an honest verdict (ADR 0006). */
export default function ModelLab() {
  const { data, loading, error, refetch } = useApi((signal) => getModels(signal), [])
  const selected = data?.models?.find((m) => m.selected) ?? data?.models?.find((m) => m.name === data?.selected)

  return (
    <>
      <PageHeader
        title="Model Lab: next-year risk classification"
        subtitle="Can last years' crime data predict which district will be Low, Medium or High risk next year? Here is how we tested that, and the answer."
      />

      {loading && !data && (
        <Card>
          <LoadingState label="Loading model results…" height="min-h-56" />
        </Card>
      )}
      {error && !data && (
        <Card>
          <ErrorState message={error} onRetry={refetch} />
        </Card>
      )}

      {data && (
        <>
          <VerdictPanel verdict={data.verdict} />

          <Section id="metrics" kicker="Evidence" title="How well does it score?">
            <MetricComparison evalTable={data.eval_table} selectedLabel={selected?.label} />
          </Section>

          <Section id="models" kicker="Models" title="The two candidates">
            <ModelCards models={data.models} />
          </Section>

          <Section id="split" kicker="Method" title="Testing on the future only">
            <Partitions partitions={data.partitions} />
          </Section>
        </>
      )}

      <Section id="features" kicker="Inside the model" title="Features and districts">
        <div className="space-y-6">
          <FeatureImportance />
          <AreaPerformance />
        </div>
      </Section>

      <Section id="predictions" kicker="Audit trail" title="Every prediction">
        <PredictionsExplorer />
      </Section>

      <Section id="gallery" kicker="Figures" title="Plot gallery">
        <Card>
          <ArtifactGallery stage="model" />
        </Card>
      </Section>

      <Disclaimer className="mt-10 border-t border-slate-200 pt-4">
        Results come from a small set of district-level yearly records, scored only on years the model never trained on. The model is a research exercise
        and is not used to raise alerts.
      </Disclaimer>
    </>
  )
}
