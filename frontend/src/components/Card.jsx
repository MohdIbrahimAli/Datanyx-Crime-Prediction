/**
 * White surface with subtle border. Base building block for everything on a page.
 * Props: as (tag, default "div"), padded (default true), className, children, ...rest.
 */
export default function Card({ as: Tag = 'div', padded = true, className = '', children, ...rest }) {
  return (
    <Tag
      className={`rounded-xl border border-slate-200 bg-white shadow-card ${padded ? 'p-4 sm:p-5' : ''} ${className}`}
      {...rest}
    >
      {children}
    </Tag>
  )
}
