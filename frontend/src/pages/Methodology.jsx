import { useState } from 'react'
import PageHeader from '../components/PageHeader.jsx'
import Card from '../components/Card.jsx'
import Disclaimer from '../components/Disclaimer.jsx'
import ArtifactGallery from './trends/common/Gallery.jsx'
import { Section, Segmented } from './trends/common/ui.jsx'
import Pipeline from './methodology/Pipeline.jsx'
import Sources from './methodology/Sources.jsx'
import Documents from './methodology/Documents.jsx'

const STAGES = [
  { value: 'cleaning', label: 'Data cleaning', text: 'Checks on the official and news tables before any analysis: missing values, outliers, coverage by year.' },
  { value: 'spatial', label: 'Spatial', text: 'Placing incidents on the H3 hexagon grid, and how crime counts spread across space and time.' },
]

function Galleries() {
  const [stage, setStage] = useState('cleaning')
  const current = STAGES.find((s) => s.value === stage)
  return (
    <Card>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-2xl text-sm text-slate-600">{current.text}</p>
        <Segmented label="Pipeline stage" value={stage} onChange={setStage} options={STAGES.map(({ value, label }) => ({ value, label }))} />
      </div>
      <ArtifactGallery key={stage} stage={stage} />
    </Card>
  )
}

/** Methodology: pipeline, data sources, supporting figures, and the decision records behind the build. */
export default function Methodology() {
  return (
    <>
      <PageHeader
        title="How it works"
        subtitle="From raw headlines and yearly official tables to a verified map and early warnings: what each step does, what it is built on, and where it is still simple."
      />

      <Section id="pipeline" kicker="Pipeline" title="From source to screen" className="mt-0">
        <Card>
          <Pipeline />
        </Card>
      </Section>

      <Section id="sources" kicker="Inputs" title="Data sources">
        <Sources />
        <Disclaimer className="mt-2">
          News coverage is a few days old and uneven across districts; official data is annual and lags by a year or more. The two are shown side by
          side, never merged into one number.
        </Disclaimer>
      </Section>

      <Section id="figures" kicker="Evidence" title="Figures from the pipeline">
        <Galleries />
      </Section>

      <Section id="decisions" kicker="Record" title="Decisions and reports">
        <Documents />
      </Section>
    </>
  )
}
