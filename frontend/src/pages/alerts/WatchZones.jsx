import { useState } from 'react'
import { Eye, MapPin, Plus, Trash2 } from 'lucide-react'
import { createWatchZone, deleteWatchZone, errorMessage } from '../../api/client.js'
import Card from '../../components/Card.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import { formatNumber } from '../../utils/format.js'
import { apiErrorText } from './alertUtils.js'

const inputCls =
  'h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-card placeholder:text-slate-400 focus:border-accent-700'
const labelCls = 'mb-1 block text-xs font-medium text-slate-500'

function ZoneRow({ zone, confirming, busy, onAskDelete, onCancel, onConfirm }) {
  const cats = zone.categories ?? []
  return (
    <li className="py-3 first:pt-0 last:pb-0">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900">{zone.name}</p>
          <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-500">
            <MapPin size={11} aria-hidden="true" />
            {zone.district}
          </p>
        </div>
        {!confirming && (
          <button
            type="button"
            onClick={onAskDelete}
            aria-label={`Delete watch zone ${zone.name}`}
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-500 hover:bg-danger-50 hover:text-danger-700"
          >
            <Trash2 size={16} aria-hidden="true" />
          </button>
        )}
      </div>

      <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Categories followed">
        {cats.length ? (
          cats.map((c) => (
            <li key={c} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-700">{c}</li>
          ))
        ) : (
          <li className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-700">All categories</li>
        )}
      </ul>

      <p className="mt-2 text-xs text-slate-500">
        <span className="font-semibold tabular-nums text-slate-800">{formatNumber(zone.alert_count)}</span> alerts
        {' · '}
        <span className="font-semibold tabular-nums text-slate-800">{formatNumber(zone.incident_count)}</span> news reports
      </p>

      {confirming && (
        <div role="alertdialog" aria-label={`Confirm deleting ${zone.name}`} className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-danger-600/20 bg-danger-50 px-3 py-2">
          <p className="text-sm text-danger-700">Stop following this zone?</p>
          <div className="ml-auto flex gap-2">
            <button
              type="button"
              onClick={onCancel}
              disabled={busy}
              className="h-8 rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={onConfirm}
              disabled={busy}
              className="h-8 rounded-lg bg-danger-600 px-3 text-sm font-medium text-white hover:bg-danger-700 disabled:opacity-60"
            >
              {busy ? 'Deleting…' : 'Delete zone'}
            </button>
          </div>
        </div>
      )}
    </li>
  )
}

function CreateForm({ districts, categories, onCreated }) {
  const [name, setName] = useState('')
  const [district, setDistrict] = useState('')
  const [picked, setPicked] = useState([])
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [notice, setNotice] = useState('')

  const toggleCategory = (c) => setPicked((cur) => (cur.includes(c) ? cur.filter((x) => x !== c) : [...cur, c]))

  const submit = async (e) => {
    e.preventDefault()
    const trimmed = name.trim()
    const next = {}
    if (!trimmed) next.name = 'Enter a name for this zone.'
    if (!district) next.district = 'Choose a district.'
    setErrors(next)
    setNotice('')
    if (Object.keys(next).length) return

    setSubmitting(true)
    try {
      const body = { name: trimmed, district }
      if (picked.length) body.categories = picked
      await createWatchZone(body)
      setName('')
      setDistrict('')
      setPicked([])
      setNotice(`Now following "${trimmed}".`)
      onCreated()
    } catch (err) {
      setErrors({ form: apiErrorText(err, errorMessage(err)) })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={submit} noValidate aria-label="Create a watch zone" className="space-y-3">
      <div>
        <label htmlFor="zone-name" className={labelCls}>Zone name</label>
        <input
          id="zone-name"
          type="text"
          value={name}
          maxLength={80}
          placeholder="e.g. Cyberabad narcotics"
          onChange={(e) => setName(e.target.value)}
          aria-invalid={errors.name ? 'true' : undefined}
          aria-describedby={errors.name ? 'zone-name-error' : undefined}
          className={inputCls}
        />
        {errors.name && <p id="zone-name-error" className="mt-1 text-xs text-danger-700">{errors.name}</p>}
      </div>

      <div>
        <label htmlFor="zone-district" className={labelCls}>District</label>
        <select
          id="zone-district"
          value={district}
          onChange={(e) => setDistrict(e.target.value)}
          aria-invalid={errors.district ? 'true' : undefined}
          aria-describedby={errors.district ? 'zone-district-error' : undefined}
          className={inputCls}
        >
          <option value="">Choose a district</option>
          {districts.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        {errors.district && <p id="zone-district-error" className="mt-1 text-xs text-danger-700">{errors.district}</p>}
      </div>

      {categories.length > 0 && (
        <fieldset>
          <legend className={labelCls}>Crime categories (optional)</legend>
          <div className="grid max-h-40 grid-cols-1 gap-x-3 gap-y-1.5 overflow-y-auto rounded-lg border border-slate-200 p-2.5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            {categories.map((c, idx) => (
              <label key={c} htmlFor={`zone-cat-${idx}`} className="flex cursor-pointer items-start gap-2 text-sm text-slate-700">
                <input
                  id={`zone-cat-${idx}`}
                  type="checkbox"
                  checked={picked.includes(c)}
                  onChange={() => toggleCategory(c)}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-slate-300 accent-accent-700"
                />
                {c}
              </label>
            ))}
          </div>
          <p className="mt-1 text-xs text-slate-500">Leave empty to follow every category.</p>
        </fieldset>
      )}

      {errors.form && (
        <p role="alert" className="rounded-lg border border-danger-600/20 bg-danger-50 px-3 py-2 text-sm text-danger-700">
          {errors.form}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-lg border border-ok-600/20 bg-ok-50 px-3 py-2 text-sm text-ok-700">
          {notice}
        </p>
      )}

      <button
        type="submit"
        disabled={submitting}
        className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-accent-700 px-4 text-sm font-semibold text-white shadow-card hover:bg-accent-800 disabled:opacity-60"
      >
        <Plus size={16} aria-hidden="true" />
        {submitting ? 'Creating…' : 'Create watch zone'}
      </button>
    </form>
  )
}

/**
 * Watch zones panel: list of followed zones (with confirm-before-delete) and a create form.
 * `zones` is a useApi result for GET /api/watch-zones; `onChanged` refetches zones and alerts.
 */
export default function WatchZones({ zones, districts, categories, onChanged }) {
  const [confirmId, setConfirmId] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [deleteError, setDeleteError] = useState('')

  const remove = async (zone) => {
    setBusyId(zone.id)
    setDeleteError('')
    try {
      await deleteWatchZone(zone.id)
      setConfirmId(null)
      onChanged()
    } catch (err) {
      setDeleteError(apiErrorText(err, errorMessage(err)))
    } finally {
      setBusyId(null)
    }
  }

  const list = zones.data ?? []

  return (
    <Card as="section" aria-labelledby="zones-heading">
      <div className="mb-3 flex items-center gap-2">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-50 text-accent-700" aria-hidden="true">
          <Eye size={16} />
        </span>
        <h2 id="zones-heading" className="text-base font-semibold text-slate-900">Watch zones</h2>
      </div>
      <p className="mb-3 text-sm text-slate-600">Follow a district to see only the alerts and reports that matter to you.</p>

      {zones.loading && !zones.data && <LoadingState label="Loading watch zones…" height="min-h-28" />}
      {zones.error && !zones.data && <ErrorState message={zones.error} onRetry={zones.refetch} className="min-h-28" />}
      {zones.data && list.length === 0 && (
        <EmptyState title="No watch zones yet" message="Create one below to follow a district." icon={Eye} className="min-h-28" />
      )}
      {list.length > 0 && (
        <ul className="divide-y divide-slate-100" aria-label="Your watch zones">
          {list.map((z) => (
            <ZoneRow
              key={z.id}
              zone={z}
              confirming={confirmId === z.id}
              busy={busyId === z.id}
              onAskDelete={() => {
                setDeleteError('')
                setConfirmId(z.id)
              }}
              onCancel={() => setConfirmId(null)}
              onConfirm={() => remove(z)}
            />
          ))}
        </ul>
      )}
      {deleteError && (
        <p role="alert" className="mt-3 rounded-lg border border-danger-600/20 bg-danger-50 px-3 py-2 text-sm text-danger-700">
          {deleteError}
        </p>
      )}

      <div className="mt-4 border-t border-slate-100 pt-4">
        <h3 className="mb-3 text-sm font-semibold text-slate-900">Add a watch zone</h3>
        <CreateForm districts={districts} categories={categories} onCreated={onChanged} />
      </div>

      <Disclaimer className="mt-4">There is no sign-in in this demo: watch zones are stored on the server and shared by everyone using it.</Disclaimer>
    </Card>
  )
}
