import type { ReactNode } from 'react'
import type { Resource } from '../api/useApi'

interface PanelProps<T> {
  title: string
  resource: Resource<T>
  aside?: ReactNode
  className?: string
  children: (data: T) => ReactNode
}

export function Panel<T>({ title, resource, aside, className, children }: PanelProps<T>) {
  return (
    <section className={`panel ${className ?? ''}`} aria-labelledby={`${slug(title)}-title`}>
      <header className="panel-head">
        <h2 id={`${slug(title)}-title`}>{title}</h2>
        {aside}
      </header>
      <ResourceView resource={resource}>{children}</ResourceView>
    </section>
  )
}

export function ResourceView<T>({
  resource,
  children,
}: {
  resource: Resource<T>
  children: (data: T) => ReactNode
}) {
  if (resource.status === 'loading') return <p className="muted">Loading…</p>
  if (resource.status === 'error') {
    return (
      <p className="error" role="alert">
        Could not load: {resource.message}
      </p>
    )
  }
  return children(resource.data)
}

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, '-')
