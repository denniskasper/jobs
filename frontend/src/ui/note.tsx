import { type ReactNode, useEffect, useRef } from 'react'

import type { Unreadable } from '../api/generated'
import type { NotDone } from '../api/request'
import { classes } from './classes'

/** What the page says about itself. */
export function Note({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <p className={classes('max-w-[68ch] text-small wrap-anywhere text-ink-2', className)}>{children}</p>
  )
}

/** What the page says when something happened, read out as it appears. */
export function Status({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div role="status" className={classes('max-w-[68ch] text-small wrap-anywhere text-ink-2', className)}>
      {children}
    </div>
  )
}

/** What went wrong, marked down the margin in red pencil, the way a reader marks a page. */
export function Alert({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      role="alert"
      className={classes(
        'max-w-[72ch] border-l-3 border-strike py-0.5 pl-3 text-small wrap-anywhere text-ink',
        className,
      )}
    >
      {children}
    </div>
  )
}

/** Why what was asked for was not done, brought into view when it is not. */
export function Refused({ what = 'Not done.', why }: { what?: string; why: NotDone | null }) {
  const here = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (why) here.current?.scrollIntoView({ block: 'nearest' })
  }, [why])
  if (!why) return null
  return (
    <div ref={here} className="scroll-my-24">
      <Alert>
        <strong>{what}</strong> {why.message}
      </Alert>
    </div>
  )
}

interface UnreadablesProps {
  files: Unreadable[]
  /** What they are, for one and for several. */
  one: string
  several: string
  remedy: string
  name?: (file: Unreadable) => ReactNode
}

/** The files that could not be read, each with why. */
export function Unreadables({ files, one, several, remedy, name }: UnreadablesProps) {
  if (files.length === 0) return null
  return (
    <Alert>
      <p>
        <strong>
          {files.length} {files.length === 1 ? one : several} could not be read.
        </strong>{' '}
        {remedy}
      </p>
      <ul className="mt-1.5 list-disc pl-5">
        {files.map((file) => (
          <li key={file.name}>
            {name ? name(file) : file.name}: {file.reason}
          </li>
        ))}
      </ul>
    </Alert>
  )
}
