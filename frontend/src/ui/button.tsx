import { Link, type LinkComponentProps } from '@tanstack/react-router'
import type { ComponentProps } from 'react'

import { classes } from './classes'

type Look = 'go' | 'quiet' | 'danger' | 'small'

const LOOKS: Record<Look, string> = {
  /** What goes ahead. */
  go: 'min-h-11 px-5 bg-ink text-ground border-ink text-body wide:min-h-9 wide:px-4 wide:text-small',
  /** What takes something back, or stands beside what goes ahead. */
  quiet:
    'min-h-11 px-5 text-ink border-ink-3/60 hover:border-ink text-body wide:min-h-9 wide:px-4 wide:text-small',
  danger:
    'min-h-11 px-5 bg-strike text-ground border-strike text-body wide:min-h-9 wide:px-4 wide:text-small',
  /** One of several, on a line of a list. */
  small: 'min-h-10 px-3 text-ink border-ink-3/60 hover:border-ink text-small wide:min-h-8',
}

const EVERY =
  'inline-flex items-center justify-center gap-2 rounded-control border font-label font-semibold ' +
  'whitespace-nowrap transition-[opacity,border-color] duration-150 hover:opacity-90'

interface Props extends ComponentProps<'button'> {
  look?: Look
  /** What the button says while what it started is still going, which also stops a second press. */
  busy?: string | false
}

export function Button({ look = 'go', busy, className, children, disabled, ...rest }: Props) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || Boolean(busy)}
      aria-busy={busy ? true : undefined}
      className={classes(
        EVERY,
        LOOKS[look],
        busy ? 'cursor-progress opacity-60' : 'disabled:opacity-50',
        className,
      )}
    >
      {busy ? (
        <>
          <Turning />
          {busy}
        </>
      ) : (
        children
      )}
    </button>
  )
}

/** A link that looks like the button it stands in for. */
export function ButtonLink({
  look = 'go',
  className,
  ...rest
}: LinkComponentProps & { look?: Look; className?: string }) {
  return <Link {...rest} className={classes(EVERY, LOOKS[look], className)} />
}

export function Turning() {
  return (
    <span
      aria-hidden="true"
      className="inline-block size-[0.8em] flex-none rounded-full border-[1.5px] border-current border-r-transparent motion-safe:animate-spin"
    />
  )
}
