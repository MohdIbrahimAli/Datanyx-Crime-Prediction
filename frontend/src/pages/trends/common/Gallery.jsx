import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, ExternalLink, Eye, EyeOff, ImageOff, Map as MapIcon, X } from 'lucide-react'
import { getArtifacts } from '../../../api/client.js'
import { useApi } from '../../../hooks/useApi.js'
import LoadingState from '../../../components/LoadingState.jsx'
import ErrorState from '../../../components/ErrorState.jsx'
import EmptyState from '../../../components/EmptyState.jsx'

/** Modal image viewer on the native <dialog> element: Esc closes, focus is trapped, arrows move between figures. */
function Lightbox({ items, index, onClose, onIndex }) {
  const ref = useRef(null)
  const item = items[index]

  useEffect(() => {
    const dialog = ref.current
    const opener = document.activeElement
    if (dialog && !dialog.open) dialog.showModal()
    return () => {
      if (dialog?.open) dialog.close()
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [])

  const step = (delta) => onIndex((index + delta + items.length) % items.length)

  return (
    <dialog
      ref={ref}
      aria-label={item.title}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      onKeyDown={(e) => {
        if (e.key === 'ArrowLeft') step(-1)
        if (e.key === 'ArrowRight') step(1)
      }}
      className="m-auto w-[min(96vw,1200px)] max-w-none rounded-xl bg-white p-0 shadow-2xl backdrop:bg-slate-900/70"
    >
      <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-4 py-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-slate-900 sm:text-base">{item.title}</h3>
          <p className="text-xs text-slate-500">Figure {index + 1} of {items.length}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close image"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
        >
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <div className="relative flex items-center justify-center bg-slate-50 p-2 sm:p-4">
        <img src={item.url} alt={item.caption || item.title} className="max-h-[70vh] w-auto max-w-full object-contain" />
        {items.length > 1 && (
          <>
            <button
              type="button"
              onClick={() => step(-1)}
              aria-label="Previous figure"
              className="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-2 shadow ring-1 ring-slate-200 hover:bg-white"
            >
              <ChevronLeft size={18} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => step(1)}
              aria-label="Next figure"
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-2 shadow ring-1 ring-slate-200 hover:bg-white"
            >
              <ChevronRight size={18} aria-hidden="true" />
            </button>
          </>
        )}
      </div>
      {item.caption && <p className="px-4 py-3 text-sm text-slate-600">{item.caption}</p>}
    </dialog>
  )
}

function FigureCard({ artifact, onOpen }) {
  const [failed, setFailed] = useState(false)
  return (
    <figure className="flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card">
      <button
        type="button"
        onClick={onOpen}
        aria-label={`Enlarge figure: ${artifact.title}`}
        className="group flex aspect-[4/3] items-center justify-center overflow-hidden bg-slate-50"
      >
        {failed ? (
          <span className="flex flex-col items-center gap-1 text-xs text-slate-500">
            <ImageOff size={20} aria-hidden="true" />
            Image unavailable
          </span>
        ) : (
          <img
            src={artifact.url}
            alt={artifact.caption || artifact.title}
            loading="lazy"
            onError={() => setFailed(true)}
            className="h-full w-full object-contain transition-transform duration-200 group-hover:scale-[1.02]"
          />
        )}
      </button>
      <figcaption className="flex-1 border-t border-slate-100 px-3 py-2.5">
        <p className="text-sm font-medium leading-snug text-slate-900">{artifact.title}</p>
        {artifact.caption && <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{artifact.caption}</p>}
      </figcaption>
    </figure>
  )
}

function MapCard({ artifact }) {
  const [preview, setPreview] = useState(false)
  return (
    <div className="flex flex-col overflow-hidden rounded-xl border border-accent-200 bg-accent-50/40 shadow-card">
      <div className="flex flex-1 flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-accent-700 ring-1 ring-accent-200" aria-hidden="true">
            <MapIcon size={20} />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-slate-900">{artifact.title}</p>
            {artifact.caption && <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{artifact.caption}</p>}
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <a
            href={artifact.url}
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-1.5 rounded-lg bg-accent-700 px-3 py-2 text-sm font-semibold text-white hover:bg-accent-800"
          >
            <ExternalLink size={15} aria-hidden="true" />
            Open interactive H3 map
          </a>
          <button
            type="button"
            onClick={() => setPreview((p) => !p)}
            aria-expanded={preview}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            {preview ? <EyeOff size={15} aria-hidden="true" /> : <Eye size={15} aria-hidden="true" />}
            {preview ? 'Hide preview' : 'Preview here'}
          </button>
        </div>
      </div>
      {preview && <iframe src={artifact.url} title={artifact.title} loading="lazy" className="h-[26rem] w-full border-t border-accent-200 bg-white" />}
    </div>
  )
}

/**
 * Responsive grid of figures for one pipeline stage ("cleaning" | "spatial" | "model").
 * Plots open in a lightbox; interactive maps get an "Open" link and an optional inline preview.
 */
export default function ArtifactGallery({ stage }) {
  const { data, loading, error, refetch } = useApi((signal) => getArtifacts({ stage }, signal), [stage])
  const [openIndex, setOpenIndex] = useState(null)

  if (loading && !data) return <LoadingState label="Loading figures…" height="min-h-48" />
  if (error && !data) return <ErrorState message={error} onRetry={refetch} />
  const artifacts = data ?? []
  if (!artifacts.length) return <EmptyState title="No figures for this stage" message="Figures appear once the pipeline outputs are generated." className="min-h-40" />

  const plots = artifacts.filter((a) => a.kind !== 'map')

  return (
    <>
      <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {artifacts.map((a) => (
          <li key={a.id} className={a.kind === 'map' ? 'sm:col-span-2 lg:col-span-3' : ''}>
            {a.kind === 'map' ? (
              <MapCard artifact={a} />
            ) : (
              <FigureCard artifact={a} onOpen={() => setOpenIndex(plots.findIndex((p) => p.id === a.id))} />
            )}
          </li>
        ))}
      </ul>
      {openIndex !== null && plots[openIndex] && (
        <Lightbox items={plots} index={openIndex} onClose={() => setOpenIndex(null)} onIndex={setOpenIndex} />
      )}
    </>
  )
}
