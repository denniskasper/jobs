import { type ReactNode, createContext, use, useEffect, useRef, useState } from 'react'

import { Alert } from './note'

/** Something that was asked for and not done. */
export interface Refusal {
  /** What did not happen, in two or three words. */
  what: string
  why: string
}

const Place = createContext<{
  refusal: Refusal | null
  report: (refusal: Refusal | null) => void
}>({ refusal: null, report: () => {} })

/** A place on a page that says why the last thing asked for in it was not done. It is the place that
 * remembers, not the form: what is refused is often so because the page was out of date, and once it
 * is not, the form may be gone. */
export function Refusing({ initial = null, children }: { initial?: Refusal | null; children: ReactNode }) {
  const [refusal, report] = useState(initial)
  return <Place value={{ refusal, report }}>{children}</Place>
}

export const useReport = () => use(Place).report

/** Why the last thing asked for here was not done, brought into view when it was not. */
export function Refused() {
  const { refusal } = use(Place)
  const here = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (refusal) here.current?.scrollIntoView({ block: 'nearest' })
  }, [refusal])
  if (!refusal) return null
  return (
    <div ref={here} className="scroll-my-24">
      <Alert>
        <strong>{refusal.what}</strong> {refusal.why}
      </Alert>
    </div>
  )
}
