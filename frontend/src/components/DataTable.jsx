import { useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import EmptyState from './EmptyState.jsx'

const cmp = (a, b) => {
  const an = a === null || a === undefined
  const bn = b === null || b === undefined
  if (an || bn) return an === bn ? 0 : an ? 1 : -1 // nulls last
  if (typeof a === 'number' && typeof b === 'number') return a - b
  return String(a).localeCompare(String(b), 'en', { numeric: true, sensitivity: 'base' })
}

/**
 * Compact, sortable table. Scrolls horizontally inside its own container on narrow screens.
 *
 * Props:
 *  - columns: [{ key, header, render?(row) -> node, sortable? (default true), sortValue?(row), align? ("left"|"right"|"center"),
 *               numeric? (right-aligned, tabular figures), className? (cell classes), width? }]
 *  - rows: array of objects
 *  - rowKey: field name or (row) -> key (default "id")
 *  - initialSort: { key, dir: "asc"|"desc" }
 *  - onRowClick(row): optional, makes rows clickable (keyboard accessible)
 *  - emptyMessage: shown when rows is empty
 *  - caption: visually hidden table caption for screen readers
 */
export default function DataTable({ columns, rows, rowKey = 'id', initialSort, onRowClick, emptyMessage = 'No rows to show.', caption }) {
  const [sort, setSort] = useState(initialSort ?? null)

  const sorted = useMemo(() => {
    if (!sort) return rows
    const col = columns.find((c) => c.key === sort.key)
    if (!col) return rows
    const val = col.sortValue ?? ((r) => r[col.key])
    const dir = sort.dir === 'desc' ? -1 : 1
    return [...rows].sort((a, b) => {
      const av = val(a)
      const bv = val(b)
      // keep nulls last regardless of direction
      if (av === null || av === undefined || bv === null || bv === undefined) return cmp(av, bv)
      return cmp(av, bv) * dir
    })
  }, [rows, columns, sort])

  const toggle = (key) =>
    setSort((s) => (s?.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'asc' }))

  if (!rows?.length) return <EmptyState title={emptyMessage} className="min-h-28" />

  const alignCls = (c) => (c.align === 'right' || c.numeric ? 'text-right' : c.align === 'center' ? 'text-center' : 'text-left')

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200">
      <table className="w-full border-collapse text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
          <tr>
            {columns.map((c) => {
              const sortable = c.sortable !== false
              const active = sort?.key === c.key
              const Icon = !active ? ArrowUpDown : sort.dir === 'asc' ? ArrowUp : ArrowDown
              return (
                <th
                  key={c.key}
                  scope="col"
                  style={c.width ? { width: c.width } : undefined}
                  aria-sort={active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}
                  className={`whitespace-nowrap border-b border-slate-200 px-3 py-2 ${alignCls(c)}`}
                >
                  {sortable ? (
                    <button
                      type="button"
                      onClick={() => toggle(c.key)}
                      className={`inline-flex items-center gap-1 uppercase tracking-wide hover:text-slate-800 ${active ? 'text-slate-800' : ''}`}
                    >
                      {c.header}
                      <Icon size={12} aria-hidden="true" className={active ? '' : 'opacity-40'} />
                    </button>
                  ) : (
                    c.header
                  )}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {sorted.map((row, i) => {
            const key = typeof rowKey === 'function' ? rowKey(row) : (row[rowKey] ?? i)
            const clickable = typeof onRowClick === 'function'
            return (
              <tr
                key={key}
                onClick={clickable ? () => onRowClick(row) : undefined}
                onKeyDown={clickable ? (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onRowClick(row)) : undefined}
                tabIndex={clickable ? 0 : undefined}
                className={`odd:bg-white even:bg-slate-50/40 ${clickable ? 'cursor-pointer hover:bg-accent-50/60' : ''}`}
              >
                {columns.map((c) => (
                  <td key={c.key} className={`px-3 py-2 text-slate-700 ${alignCls(c)} ${c.numeric ? 'tabular-nums' : ''} ${c.className ?? ''}`}>
                    {c.render ? c.render(row) : (row[c.key] ?? '—')}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
