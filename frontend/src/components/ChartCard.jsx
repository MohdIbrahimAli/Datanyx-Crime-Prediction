import Card from './Card.jsx'

/**
 * Titled container for a chart or table. Props: title, description (optional), actions (node, optional),
 * children (the chart; give it its own height, e.g. a ResponsiveContainer inside a h-72 div), className.
 */
export default function ChartCard({ title, description, actions, children, className = '' }) {
  return (
    <Card as="section" className={className}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-slate-900">{title}</h2>
          {description && <p className="mt-0.5 text-sm text-slate-500">{description}</p>}
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>
      {children}
    </Card>
  )
}
