import type { ReactNode } from 'react'

import type { NotDone } from '../api/request'
import { Button } from '../ui/button'
import { Refused } from '../ui/note'
import { Page } from '../ui/page'

interface Props<Answer> {
  /** What a query of the generated client gives, as much of it as is needed. */
  asked: {
    data: Answer | undefined
    error: NotDone | null
    isFetching: boolean
    refetch: () => Promise<unknown>
  }
  /** What the page is headed while there is nothing to show on it. */
  heading: string
  children: (answer: Answer) => ReactNode
}

/** A page once what it shows is there, and why when it cannot be. */
export function Loaded<Answer>({ asked, heading, children }: Props<Answer>) {
  if (asked.data !== undefined) return children(asked.data)
  return (
    <Page name={heading} heading={heading}>
      {asked.error && (
        <>
          <Refused what="Nothing to show." why={asked.error} />
          <Button look="quiet" busy={asked.isFetching && 'Trying…'} onClick={() => void asked.refetch()}>
            Try again
          </Button>
        </>
      )}
    </Page>
  )
}
