import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { BookOpen, ChartLine, FlaskConical, LayoutDashboard, Map, Menu, ShieldCheck, Siren, X } from 'lucide-react'
import { useApi } from '../hooks/useApi.js'
import { getHealth } from '../api/client.js'
import { formatDate, formatDateTime, formatNumber, formatRelative } from '../utils/format.js'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/map', label: 'Live Map', icon: Map },
  { to: '/trends', label: 'Trends', icon: ChartLine },
  { to: '/alerts', label: 'Alerts', icon: Siren },
  { to: '/model', label: 'Model Lab', icon: FlaskConical },
  { to: '/methodology', label: 'Methodology', icon: BookOpen },
]

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-700 text-white" aria-hidden="true">
        <ShieldCheck size={20} />
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold text-slate-900">Telangana</p>
        <p className="text-xs text-slate-500">Crime Early-Warning</p>
      </div>
    </div>
  )
}

function NavList({ onNavigate }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-1">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              isActive ? 'bg-accent-50 text-accent-700' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`
          }
        >
          <Icon size={18} aria-hidden="true" />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}

/**
 * Application frame: left sidebar (drawer below 768 px), top bar with page title and
 * "Last ingested <relative> · N new today" from /api/health (falls back to built_at), and the routed page in <Outlet />.
 * Use as the layout route element in App.jsx. No props.
 */
export default function AppShell() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const { data: health, error } = useApi((signal) => getHealth(signal), [])
  const current = NAV.find((n) => (n.end ? pathname === n.to : pathname.startsWith(n.to))) ?? NAV[0]

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open])

  const ingested = health?.last_ingested_at
  const newToday = health?.new_today
  const status = ingested
    ? {
        text: `Last ingested ${formatRelative(ingested)}${newToday !== null && newToday !== undefined ? ` · ${formatNumber(newToday)} new today` : ''}`,
        short: `Ingested ${formatRelative(ingested)}`,
        live: true,
      }
    : health?.built_at
      ? { text: `Data updated ${formatDateTime(health.built_at)}`, short: `Updated ${formatDate(health.built_at)}`, live: true }
      : error
        ? { text: 'Data service offline', short: 'Offline', live: false }
        : { text: 'Checking data…', short: 'Checking…', live: null }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:shadow-lg"
      >
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-slate-200 bg-white px-3 py-4 md:flex">
        <div className="px-2 pb-5">
          <Brand />
        </div>
        <NavList />
        <p className="mt-auto px-3 text-xs leading-relaxed text-slate-400">
          Decision support only. Reported incidents are not proof of crime.
        </p>
      </aside>

      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setOpen(false)} aria-hidden="true" />
          <div className="absolute inset-y-0 left-0 flex w-64 max-w-[80vw] flex-col bg-white px-3 py-4 shadow-xl">
            <div className="flex items-center justify-between px-2 pb-5">
              <Brand />
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close menu"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <NavList onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <div className="md:pl-60">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6 lg:px-8">
          <button
            type="button"
            onClick={() => setOpen(true)}
            aria-label="Open menu"
            aria-expanded={open}
            className="-ml-1.5 rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 md:hidden"
          >
            <Menu size={20} aria-hidden="true" />
          </button>
          <p className="min-w-0 flex-1 truncate text-sm font-semibold text-slate-900">
            <span className="hidden text-slate-400 sm:inline">Telangana Crime Early-Warning / </span>
            {current.label}
          </p>
          <p
            className="flex shrink-0 items-center gap-1.5 text-xs text-slate-500"
            aria-live="polite"
          >
            <span
              className={`h-2 w-2 rounded-full ${status.live === true ? 'bg-ok-600' : status.live === false ? 'bg-danger-600' : 'bg-slate-300'}`}
              aria-hidden="true"
            />
            <span className="hidden sm:inline">{status.text}</span>
            <span className="sm:hidden">{status.short}</span>
          </p>
        </header>

        <main id="main" className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
