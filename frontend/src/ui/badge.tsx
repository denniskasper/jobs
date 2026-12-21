import type { ReactNode } from 'react'

import type { Condition, State, Status } from '../api/generated'
import { classes } from './classes'

/** A colour, which never stands without its word. */
export type Tone = 'good' | 'waiting' | 'attention' | 'past'

const DOTS: Record<Tone, string> = {
  good: 'bg-interview',
  waiting: 'bg-waiting',
  attention: 'bg-todo ring-1 ring-todo-ring',
  past: 'border-[1.5px] border-ink-3/70',
}

export function Mark({ tone, className }: { tone: Tone; className?: string }) {
  return (
    <span aria-hidden="true" className={classes('size-[9px] flex-none rounded-full', DOTS[tone], className)} />
  )
}

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span
      className={classes(
        'inline-flex items-baseline gap-2 font-label text-small whitespace-nowrap',
        tone === 'good' ? 'font-semibold text-ink' : tone === 'past' ? 'text-ink-3' : 'text-ink-2',
      )}
    >
      <Mark tone={tone} className="-translate-y-px" />
      {children}
    </span>
  )
}

export const STATUS: Record<Status, { tone: Tone; label: string }> = {
  todo: { tone: 'attention', label: 'To do' },
  waiting: { tone: 'waiting', label: 'Waiting' },
  interview: { tone: 'good', label: 'Interview' },
  closed: { tone: 'past', label: 'Closed' },
}

export const HEALTH: Record<Condition, { tone: Tone; label: string }> = {
  healthy: { tone: 'good', label: 'Healthy' },
  quiet: { tone: 'past', label: 'Quiet' },
  unhealthy: { tone: 'attention', label: 'Unhealthy' },
}

export const REGISTRATION: Record<State, { tone: Tone; label: string }> = {
  waiting: { tone: 'past', label: 'Waiting' },
  'under way': { tone: 'past', label: 'Under way' },
  refused: { tone: 'attention', label: 'Refused' },
  registered: { tone: 'good', label: 'Registered' },
}
