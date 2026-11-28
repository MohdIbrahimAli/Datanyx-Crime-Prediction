import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

const components = {
  h1: (p) => <h1 className="mb-4 mt-2 text-2xl font-semibold tracking-tight text-slate-900" {...p} />,
  h2: (p) => <h2 className="mb-3 mt-8 border-b border-slate-200 pb-1.5 text-xl font-semibold text-slate-900" {...p} />,
  h3: (p) => <h3 className="mb-2 mt-6 text-base font-semibold text-slate-900" {...p} />,
  h4: (p) => <h4 className="mb-2 mt-4 text-sm font-semibold uppercase tracking-wide text-slate-600" {...p} />,
  p: (p) => <p className="my-3 leading-relaxed text-slate-700" {...p} />,
  a: (p) => <a className="font-medium text-accent-700 underline decoration-accent-200 underline-offset-2 hover:decoration-accent-700" target="_blank" rel="noreferrer noopener" {...p} />,
  ul: (p) => <ul className="my-3 list-disc space-y-1 pl-6 text-slate-700 marker:text-slate-400" {...p} />,
  ol: (p) => <ol className="my-3 list-decimal space-y-1 pl-6 text-slate-700 marker:text-slate-400" {...p} />,
  li: (p) => <li className="leading-relaxed" {...p} />,
  blockquote: (p) => <blockquote className="my-4 border-l-4 border-accent-200 bg-accent-50/50 py-1 pl-4 text-slate-700" {...p} />,
  hr: () => <hr className="my-6 border-slate-200" />,
  strong: (p) => <strong className="font-semibold text-slate-900" {...p} />,
  code: ({ className, children, ...p }) =>
    className ? (
      <code className={`${className} font-mono text-[13px]`} {...p}>{children}</code>
    ) : (
      <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.85em] text-slate-800" {...p}>{children}</code>
    ),
  pre: (p) => <pre className="my-4 overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-800" {...p} />,
  table: (p) => (
    <div className="my-4 overflow-x-auto rounded-lg border border-slate-200">
      <table className="w-full border-collapse text-sm" {...p} />
    </div>
  ),
  thead: (p) => <thead className="bg-slate-50 text-left text-xs font-medium uppercase tracking-wide text-slate-500" {...p} />,
  th: (p) => <th className="border-b border-slate-200 px-3 py-2" {...p} />,
  td: (p) => <td className="border-t border-slate-100 px-3 py-2 align-top text-slate-700" {...p} />,
  img: (p) => <img className="my-4 h-auto max-w-full rounded-lg border border-slate-200" loading="lazy" alt="" {...p} />,
}

/**
 * Renders markdown (GitHub-flavoured: tables, task lists, strikethrough) with tidy prose styles.
 * Props: children or `markdown` (string), className. Raw HTML in the source is not rendered.
 */
export default function MarkdownView({ markdown, children, className = '' }) {
  return (
    <div className={`min-w-0 break-words text-[15px] ${className}`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {markdown ?? children ?? ''}
      </ReactMarkdown>
    </div>
  )
}
