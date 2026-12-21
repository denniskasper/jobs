import { Link } from '@tanstack/react-router'
import type { CSSProperties } from 'react'

import type { ApplicationRow, Status, TimelineAnswer } from '../api/generated'
import { inFolder } from '../lib/folder'
import { Badge, STATUS } from '../ui/badge'
import { classes } from '../ui/classes'

const DOTS: Record<Status, string> = {
  interview: 'bg-interview',
  waiting: 'bg-waiting',
  closed: 'border-[1.5px] border-ink-3/70',
  // Never drawn: what is still to do was not sent.
  todo: 'bg-todo',
}

/** Where a dot, a name or a month stands: how far along the axis, and how high in its stack. */
function placed(at: number, row = 0): CSSProperties {
  return { '--at': `${at}%`, '--row': row } as CSSProperties
}

/** What went out, in the week it went out. */
export function Timeline({
  timeline,
  applications,
}: {
  timeline: TimelineAnswer
  applications: ApplicationRow[]
}) {
  if (timeline.dots.length === 0) return null
  const byFolder = new Map(applications.map((each) => [each.folder, each]))
  return (
    <figure id="timeline" className="pb-2">
      <figcaption className="mb-3 font-label text-small text-ink-3">
        Every application sent, in the week it went out
      </figcaption>
      <div
        className="relative mx-1.5 h-[calc(var(--tallest)*13px+24px)] border-b border-hair"
        style={{ '--tallest': timeline.tallest } as CSSProperties}
      >
        {timeline.dots.map(({ folder, at, row }) => {
          const application = byFolder.get(folder)
          if (!application) return null
          const { company, role, sent_on, status } = application
          const said = `${company}, ${role}: sent ${sent_on}, ${STATUS[status].label}`
          return (
            <Link
              key={folder}
              to="/applications/$company/$name"
              params={inFolder(folder)}
              title={said}
              aria-label={said}
              data-status={status}
              style={placed(at, row)}
              className={classes(
                'absolute bottom-[calc(var(--row)*13px+3px)] left-(--at) -ml-[5px] size-2.5 rounded-full outline-offset-2 hover:outline-2 hover:outline-ink',
                // The mark is small; what a finger has to hit is less so.
                'before:absolute before:-inset-x-1 before:-inset-y-0.5',
                DOTS[status],
              )}
            />
          )
        })}
        {timeline.labels.map(({ text, at, row }) => (
          <span
            key={`${at}`}
            aria-hidden="true"
            style={placed(at, row)}
            className={classes(
              'absolute bottom-[calc(var(--row)*13px+6px)] left-(--at) font-label text-fine leading-none font-semibold whitespace-nowrap',
              // Near an edge the name runs inward from its stack rather than past the edge.
              at < 10 ? '-translate-x-1.5' : at > 90 ? 'translate-x-[calc(-100%+6px)]' : '-translate-x-1/2',
            )}
          >
            {text}
          </span>
        ))}
      </div>
      <div aria-hidden="true" className="relative mx-1.5 h-6">
        {timeline.months.map(({ name, at }) => (
          <span
            key={at}
            style={placed(at)}
            className="absolute top-1.5 left-(--at) font-label text-fine leading-none text-ink-3"
          >
            {name}
          </span>
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1">
        <li>
          <Badge tone="good">Interview</Badge>
        </li>
        <li>
          <Badge tone="waiting">Waiting for a reply</Badge>
        </li>
        <li>
          <Badge tone="past">Closed or rejected</Badge>
        </li>
      </ul>
    </figure>
  )
}
