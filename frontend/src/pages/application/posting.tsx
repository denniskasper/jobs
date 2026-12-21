import { type FormEvent, useState } from 'react'

import { getApplicationQueryKey, givePostingText, saveApplication } from '../../api/generated'
import { useChange } from '../../lib/query'
import { Button } from '../../ui/button'
import { Facts } from '../../ui/facts'
import { Textarea } from '../../ui/field'
import { Alert, Note, Refused, Status } from '../../ui/note'
import { Outward } from '../proposals'
import { Part, type PartProps } from './page'

interface Props extends PartProps {
  /** Whether a link brought in a second time led here. */
  again: boolean
  /** The text that came along with it. */
  broughtAlong: string
}

export function Posting({ held, at, again, broughtAlong }: Props) {
  const { posting, posting_problem } = held
  return (
    <Part id="posting" title="Posting">
      {again && (
        <Status>This Posting was already brought in, so nothing new was created.</Status>
      )}
      {posting_problem ? (
        <Alert>
          <strong>The Posting could not be read.</strong> {posting_problem}. Fix posting.yaml by hand
          and reload.
        </Alert>
      ) : !posting ? (
        <Note>This Application holds no Posting.</Note>
      ) : (
        <>
          {posting.brought_in_by_hand && (
            <Note>
              Brought in by hand on {posting.brought_in_by_hand}: what follows is what you entered,
              not what a Source read.
            </Note>
          )}
          <Facts
            facts={[
              [
                'Role',
                <Outward key="role" to={posting.url}>
                  {posting.role}
                </Outward>,
              ],
              ['Company', posting.company],
              ['Location', posting.location],
              ['Deadline', posting.deadline],
              ['Pay', posting.pay],
              ['Reference', posting.identifier],
              ['Posted', posting.posted],
            ]}
          />
          {posting.description ? (
            <div
              data-citable
              className="text-small whitespace-pre-wrap wrap-anywhere text-ink-2 desk:max-h-[32em] desk:overflow-auto"
            >
              {posting.description}
            </div>
          ) : held.takes_text ? (
            <PostingText at={at} broughtAlong={again ? broughtAlong : ''} />
          ) : (
            <Note>The Posting was kept without a description.</Note>
          )}
        </>
      )}
      <WrittenDown held={held} at={at} />
    </Part>
  )
}

function PostingText({ at, broughtAlong }: Pick<Props, 'at' | 'broughtAlong'>) {
  const [text, setText] = useState(broughtAlong)
  const giving = useChange(() => givePostingText(at.company, at.name, { text }), {
    page: getApplicationQueryKey(at.company, at.name),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    giving.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-4 pt-2">
      <Refused why={giving.error} />
      <Textarea
        id="posting-text"
        label="The Posting's text"
        lines={6}
        autoComplete="off"
        value={text}
        onChange={(event) => setText(event.target.value)}
        note={
          <>
            {broughtAlong &&
              'This is the text that came along with the link, and nothing is kept until you save it. '}
            The Posting was brought in without its text, and can be given it once: from then on it
            stays as it is saved.
          </>
        }
      />
      <Button type="submit" busy={giving.isPending && 'Saving…'}>
        Save
      </Button>
    </form>
  )
}

/** The two fields that are the user's own. */
function WrittenDown({ held, at }: PartProps) {
  // What is not being edited shows what is kept, also when that changes under the page.
  const [edited, setEdited] = useState<{ notes?: string; address?: string }>({})
  const saving = useChange(
    () =>
      saveApplication(at.company, at.name, { notes: held.notes, address: held.address, ...edited }),
    { page: getApplicationQueryKey(at.company, at.name), onDone: () => setEdited({}) },
  )

  function submit(event: FormEvent) {
    event.preventDefault()
    saving.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-5 pt-2">
      <Refused why={saving.error} />
      <Textarea
        id="notes"
        label="Notes"
        lines={6}
        value={edited.notes ?? held.notes}
        onChange={({ target }) => setEdited((before) => ({ ...before, notes: target.value }))}
      />
      <Textarea
        id="address"
        label="Employer's address"
        lines={5}
        autoComplete="off"
        note="Kept line for line as typed."
        value={edited.address ?? held.address}
        onChange={({ target }) => setEdited((before) => ({ ...before, address: target.value }))}
      />
      <Button type="submit" busy={saving.isPending && 'Saving…'}>
        Save
      </Button>
    </form>
  )
}
