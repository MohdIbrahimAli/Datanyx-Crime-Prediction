import { BadgeCheck, Database, FileCheck2, GitMerge, Globe2, Hexagon, LayoutDashboard, ScanSearch, Sparkles } from 'lucide-react'
import { Pill } from '../trends/common/ui.jsx'

/** status: complete | v0 | next. Honest build state of each step. */
const STEPS = [
  {
    icon: Globe2,
    title: 'Sources',
    text: '7 RSS feeds and GDELT for news; NCRB district tables.',
    status: 'complete',
  },
  {
    icon: FileCheck2,
    title: 'Clean & validate',
    text: 'Fix types and names, flag outliers and missing years, keep a Telangana state-total row.',
    status: 'complete',
  },
  {
    icon: ScanSearch,
    title: 'Extract what / where / when',
    text: 'Keyword rules pick the crime type, the place and the date from each article.',
    status: 'v0',
  },
  {
    icon: Hexagon,
    title: 'Geocode to H3 (r5)',
    text: 'Each report is placed on a hexagon grid, at district-centroid precision for now.',
    status: 'complete',
  },
  {
    icon: GitMerge,
    title: 'Reliability & dedupe',
    text: 'Rule-based score from publisher and corroboration; repeat reports merge into one cluster.',
    status: 'v0',
  },
  {
    icon: Database,
    title: 'Store (SQLite)',
    text: 'One local database holds incidents, clusters, alerts and official counts.',
    status: 'complete',
  },
  {
    icon: LayoutDashboard,
    title: 'Map, trends, alerts',
    text: 'What you see in this app: a live map, official trends, surge and news alerts.',
    status: 'complete',
  },
]

const STATUS = {
  complete: { label: 'Complete', tone: 'ok', dot: 'bg-ok-600' },
  v0: { label: 'v0 rules', tone: 'warn', dot: 'bg-warn-600' },
  next: { label: 'Next', tone: 'neutral', dot: 'bg-slate-400' },
}

function Legend() {
  return (
    <ul className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600" aria-label="Status key">
      {Object.values(STATUS).map((s) => (
        <li key={s.label} className="inline-flex items-center gap-1.5">
          <span className={`h-2 w-2 rounded-full ${s.dot}`} aria-hidden="true" />
          {s.label}
          <span className="text-slate-400">
            {s.tone === 'ok' && '· working end to end'}
            {s.tone === 'warn' && '· simple rules, to be upgraded'}
            {s.tone === 'neutral' && '· planned, not built'}
          </span>
        </li>
      ))}
    </ul>
  )
}

/** Responsive pipeline diagram in plain HTML/CSS: vertical on small screens, a single row on wide ones. */
export default function Pipeline() {
  return (
    <div>
      <Legend />
      <ol className="grid grid-cols-1 gap-3 xl:grid-cols-7 xl:gap-0">
        {STEPS.map(({ icon: Icon, title, text, status }, idx) => {
          const s = STATUS[status]
          return (
            <li key={title} className="relative flex gap-4 xl:flex-col xl:gap-0 xl:pr-3">
              <div className="flex flex-col items-center xl:flex-row xl:items-center">
                <span
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-accent-200 bg-accent-50 text-accent-700"
                  aria-hidden="true"
                >
                  <Icon size={20} />
                </span>
                {idx < STEPS.length - 1 && <span className="mt-2 w-px flex-1 bg-slate-200 xl:ml-2 xl:mt-0 xl:h-px xl:w-auto" aria-hidden="true" />}
              </div>
              <div className="min-w-0 flex-1 pb-3 xl:pb-0 xl:pt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Step {idx + 1}</p>
                <h3 className="mt-0.5 text-sm font-semibold leading-snug text-slate-900">{title}</h3>
                <Pill tone={s.tone} className="mt-1.5">
                  {s.label}
                </Pill>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{text}</p>
              </div>
            </li>
          )
        })}
      </ol>

      <div className="mt-5 flex items-start gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-4">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-slate-500 ring-1 ring-slate-200" aria-hidden="true">
          <Sparkles size={17} />
        </span>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-slate-900">NLP extraction</h3>
            <Pill>Next</Pill>
          </div>
          <p className="mt-1 text-sm leading-relaxed text-slate-600">
            A language model will replace the keyword rules in step 3, reading exact places, times and crime types from the text. Tables are already
            shaped for it, so the screens will not change (decision 0007).
          </p>
        </div>
      </div>

      <p className="mt-3 flex items-center gap-1.5 text-xs text-slate-500">
        <BadgeCheck size={13} aria-hidden="true" />
        Statuses describe what is built today, not what is planned.
      </p>
    </div>
  )
}
