import { type ReactNode, createContext, use } from 'react'

import { classes } from './classes'
import { usePageTitle } from '../lib/title'

/** That what is on the page may be out of date, where it is. */
export const OutOfDate = createContext<ReactNode>(null)

interface Props {
  /** What the tab is called, without the app's own name. None for the first page. */
  name?: string
  heading: ReactNode
  /** What can be done on this page as a whole. */
  actions?: ReactNode
  /** An answer came while the page was out of sight. */
  marked?: boolean
  children: ReactNode
}

export function Page({ name, heading, actions, marked = false, children }: Props) {
  usePageTitle(name ? `${name} · Job search` : 'Job search', marked)
  return (
    <main>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-x-8 gap-y-4 wide:mb-8">
        <h1 className="max-w-[24ch] font-label text-lede font-semibold tracking-[-0.012em] text-balance wrap-anywhere">
          {heading}
        </h1>
        {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
      </div>
      <div className="space-y-6">
        {use(OutOfDate)}
        {children}
      </div>
    </main>
  )
}

export function Heading({ id, children, className }: { id?: string; children: ReactNode; className?: string }) {
  return (
    <h2 id={id} className={classes('font-label text-title font-semibold', className)}>
      {children}
    </h2>
  )
}
