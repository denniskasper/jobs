import { getRouteApi, useNavigate } from '@tanstack/react-router'

import { deleteApplication, useDeletion } from '../api/generated'
import { useChange } from '../lib/query'
import { Button, ButtonLink } from '../ui/button'
import { Alert, Note } from '../ui/note'
import { Page } from '../ui/page'
import { Refused, Refusing, useReport } from '../ui/refusal'

const route = getRouteApi('/applications/$company/$name/delete')

/** What a Deletion takes along, before it does. */
export function DeleteApplicationPage() {
  return (
    <Refusing>
      <Deletion />
    </Refusing>
  )
}

function Deletion() {
  const { company, name } = route.useParams()
  const { data, error } = useDeletion(company, name)
  const navigate = useNavigate()
  const report = useReport()
  const deleting = useChange(() => deleteApplication(company, name), {
    onDone: (deleted) =>
      void navigate({ to: '/', search: { deleted: deleted.role, at: deleted.company } }),
    onRefused: (why) =>
      // It is gone all the same.
      why.written
        ? void navigate({ to: '/', state: { notCommitted: why.message } })
        : report({ what: 'Not done.', why: why.message }),
  })
  const back = { to: '/applications/$company/$name', params: { company, name } } as const

  // What could be deleted a moment ago may no longer be. One that never answered says nothing.
  if (!data || (error && error.status !== 0)) {
    return (
      <Page name="Delete" heading="Delete this Application?">
        {error && (
          <>
            <Alert>
              <strong>Not done.</strong> {error.message}
            </Alert>
            <ButtonLink look="quiet" {...back}>
              Back to the Application
            </ButtonLink>
          </>
        )}
      </Page>
    )
  }
  return (
    <Page name={`Delete ${data.role}, ${data.company}`} heading={`Delete ${data.role}?`} record>
      <section aria-labelledby="danger-title" className="space-y-4 border-t-2 border-strike pt-4">
        <h2 id="danger-title" className="font-label text-name font-semibold text-strike">
          {data.role} at {data.company}
        </h2>
        <Refused />
        {data.goes.length > 0 ? (
          <div>
            <Note>Its folder goes, and with it:</Note>
            <ul id="goes" className="mt-1 list-disc pl-5">
              {data.goes.map((each) => (
                <li key={each}>{each}</li>
              ))}
            </ul>
          </div>
        ) : (
          <Note>
            Its folder goes. It holds nothing else: no Posting, Letter, Conversation or notes.
          </Note>
        )}
        <Note>
          The shared Documents stay. The removal is committed and pushed, and only the data
          repository's history keeps what went.
        </Note>
        <div className="flex gap-2.5 *:flex-1 wide:*:flex-none">
          <Button
            look="danger"
            busy={deleting.isPending && 'Deleting…'}
            onClick={() => deleting.mutate()}
          >
            Delete
          </Button>
          <ButtonLink look="quiet" {...back}>
            Keep it
          </ButtonLink>
        </div>
      </section>
    </Page>
  )
}
