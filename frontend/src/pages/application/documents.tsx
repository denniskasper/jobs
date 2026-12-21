import { type FormEvent, useState } from 'react'

import {
  type HeldDocument,
  addHeldDocument,
  moveHeldDocument,
  removeHeldDocument,
  uploadHeldDocument,
} from '../../api/generated'
import { kilobytes } from '../../lib/words'
import { Button } from '../../ui/button'
import { Input, Select } from '../../ui/field'
import { Alert, Note } from '../../ui/note'
import { Refused } from '../../ui/refusal'
import { useApplicationChange } from './change'
import { Part, type PartProps } from './page'

export function Documents({ held, at }: PartProps) {
  const { documents, documents_problem, sent, to_add } = held
  if (documents_problem) {
    return (
      <Part id="documents" title="Documents">
        <Alert>
          <strong>Its Documents could not be read.</strong> {documents_problem}. Fix application.yaml
          by hand and reload.
        </Alert>
        <Refused />
      </Part>
    )
  }
  return (
    <Part id="documents" title="Documents">
      <HeldDocuments held={held} at={at} />
      <Refused />
      {documents.length === 0 && <Note>This Application holds no Documents.</Note>}
      {sent ? (
        <Note>This Application was sent, so its Documents stay as they are.</Note>
      ) : (
        <>
          {to_add.length > 0 && <AddShared held={held} at={at} />}
          <Upload held={held} at={at} />
        </>
      )}
    </Part>
  )
}

/** What the Application sends, in order, each with what can be done to it. */
function HeldDocuments({ held: { documents, sent }, at }: PartProps) {
  const removing = useApplicationChange(
    at,
    (document: string) => removeHeldDocument(at.company, at.name, { name: document }),
    { what: 'Not removed.' },
  )
  const moving = useApplicationChange(
    at,
    (move: { name: string; up: boolean }) => moveHeldDocument(at.company, at.name, move),
    { what: 'Not moved.' },
  )
  const changing = removing.isPending || moving.isPending

  function move(document: string, up: boolean) {
    moving.mutate({ name: document, up })
  }

  return (
    <>
      {documents.length > 0 && (
        <ol className="list-decimal pl-5 marker:text-small marker:text-ink-3">
          {documents.map((document, place) => (
            <li key={document.name} className="border-b border-hair py-2.5 pl-1 first:pt-0">
              <span className="font-medium wrap-anywhere">{document.name}</span>
              <About document={document} />
              {!sent && (
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {place > 0 && (
                    <Button
                      look="small"
                      aria-label={`Move ${document.name} up`}
                      disabled={changing}
                      onClick={() => move(document.name, true)}
                    >
                      Up
                    </Button>
                  )}
                  {place < documents.length - 1 && (
                    <Button
                      look="small"
                      aria-label={`Move ${document.name} down`}
                      disabled={changing}
                      onClick={() => move(document.name, false)}
                    >
                      Down
                    </Button>
                  )}
                  <Button
                    look="small"
                    aria-label={`Remove ${document.name}`}
                    disabled={changing}
                    onClick={() => removing.mutate(document.name)}
                  >
                    Remove
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </>
  )
}

function About({ document: { shared, size } }: { document: HeldDocument }) {
  return (
    <span className="figures block text-small text-ink-3">
      {shared ? 'Shared' : 'Its own'}
      {size === null ? (
        <>
          , <strong className="text-strike">missing from its folder</strong>
        </>
      ) : (
        `, ${kilobytes(size)}`
      )}
    </span>
  )
}

function AddShared({ held: { to_add }, at }: PartProps) {
  const [chosen, setChosen] = useState('')
  // What was chosen is no longer to be added once it has been.
  const name = to_add.includes(chosen) ? chosen : (to_add[0] ?? '')
  const adding = useApplicationChange(at, () => addHeldDocument(at.company, at.name, { name }), {
    what: 'Not added.',
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    adding.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-3 pt-2">
      <Select
        id="shared-name"
        label="A shared Document"
        value={name}
        onChange={(event) => setChosen(event.target.value)}
      >
        {to_add.map((each) => (
          <option key={each}>{each}</option>
        ))}
      </Select>
      <Button type="submit" look="quiet" busy={adding.isPending && 'Adding…'}>
        Add
      </Button>
    </form>
  )
}

function Upload({ at }: PartProps) {
  const uploading = useApplicationChange(
    at,
    (file: File) => uploadHeldDocument(at.company, at.name, { file }),
    { what: 'Not added.' },
  )

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    uploading.mutate(new FormData(form).get('file') as File, { onSuccess: () => form.reset() })
  }

  return (
    <form onSubmit={submit} className="space-y-3 pt-2">
      <Input
        id="own-file"
        name="file"
        label="A file for this Application alone"
        type="file"
        required
        accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
        note="A PDF, JPG or PNG, kept in this Application's folder under its own name."
      />
      <Button type="submit" look="quiet" busy={uploading.isPending && 'Uploading…'}>
        Upload
      </Button>
    </form>
  )
}
