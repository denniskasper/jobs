import type { ComponentProps } from 'react'

import { classes } from './classes'

/** What is out of the way until it is asked for. */
export function Disclosure({
  label,
  className,
  children,
  ...rest
}: ComponentProps<'details'> & { label: string }) {
  return (
    <details {...rest} className={classes('group', className)}>
      <summary className="no-marker flex min-h-11 items-center font-label text-body text-ink-2 hover:text-ink wide:min-h-9">
        <span
          aria-hidden="true"
          className="w-[1.2em] text-ink-3 before:content-['+'] group-open:before:content-['−']"
        />
        {label}
      </summary>
      <div className="mt-1.5">{children}</div>
    </details>
  )
}
