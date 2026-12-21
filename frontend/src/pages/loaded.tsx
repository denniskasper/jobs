import type { ReactNode } from 'react'

import type { NotDone } from '../api/request'
import { Button } from '../ui/button'
import { Alert, Status } from '../ui/note'
import { OutOfDate, Page } from '../ui/page'
import { Refusing } from '../ui/refusal'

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
  const { data, error, isFetching, refetch } = asked
  const again = (
    <Button look="small" busy={isFetching && 'Trying…'} onClick={() => void refetch()}>
      Try again
    </Button>
  )
  // What was shown a moment ago and no longer exists is not there. When the service only does not
  // answer, it stays, with what was typed on it.
  if (data !== undefined && error?.status !== 404) {
    return (
      <OutOfDate
        value={
          error && (
            <Status className="flex flex-wrap items-center gap-3">
              This page may be out of date. {error.message} {again}
            </Status>
          )
        }
      >
        <Refusing>{children(data)}</Refusing>
      </OutOfDate>
    )
  }
  return (
    <Page name={heading} heading={heading}>
      {error && (
        <>
          <Alert>
            <strong>Nothing to show.</strong> {error.message}
          </Alert>
          {again}
        </>
      )}
    </Page>
  )
}
