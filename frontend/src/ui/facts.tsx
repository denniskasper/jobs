import type { ReactNode } from 'react'

/** What is known of something, a line each. What is not known has no line. */
export function Facts({ facts }: { facts: [name: string, value: ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-0.5 text-small">
      {facts
        .filter(([, value]) => value !== null && value !== undefined && value !== '')
        .map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="font-label text-ink-3">{name}</dt>
            <dd className="figures wrap-anywhere text-ink-2">{value}</dd>
          </div>
        ))}
    </dl>
  )
}
