import { getRouteApi, useNavigate } from '@tanstack/react-router'

import { deleteApplication, useDeletion } from '../api/generated'
import { useChange } from '../lib/query'
import { Button, ButtonLink } from '../ui/button'
import { Note, Refused } from '../ui/note'
import { Page } from '../ui/page'

const route = getRouteApi('/applications/$company/$name/delete')

/** What a Deletion takes along, before it does. */
export function DeleteApplicationPage() {
  const { company, name } = route.useParams()
  const { data, error } = useDeletion(company, name)
  const navigate = useNavigate()
  const deleting = useChange(() => deleteApplication(company, name), {
    onDone: (deleted) =>
      void navigate({ to: '/', search: { deleted: deleted.role, at: deleted.company } }),
  })
  const back = { to: '/applications/$company/$name', params: { company, name } } as const

  if (!data) {
    return (
      <Page name="Delete" heading="Delete this Application?">
        {error && (
          <>
            <Refused why={error} />
            <ButtonLink look="quiet" {...back}>
              Back to the Application
            </ButtonLink>
          </>
        )}
      </Page>
    )
  }
  return (
    <Page name={`Delete ${data.role}, ${data.company}`} heading={`Delete ${data.role}?`}>
      <section aria-labelledby="danger-title" className="space-y-4 border-t-2 border-strike pt-4">
        <h2 id="danger-title" className="font-label text-name font-semibold text-strike">
          {data.role} at {data.company}
        </h2>
        <Refused why={deleting.error} />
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
