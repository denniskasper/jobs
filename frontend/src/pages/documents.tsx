import { type FormEvent, useState } from 'react'

import { addDocument, getDocumentsQueryKey, useDocuments } from '../api/generated'
import { useChange } from '../lib/query'
import { kilobytes } from '../lib/words'
import { Button } from '../ui/button'
import { Input } from '../ui/field'
import { Alert, Note } from '../ui/note'
import { Heading, Page } from '../ui/page'
import { Refused } from '../ui/refusal'
import { Loaded } from './loaded'

export function DocumentsPage() {
  const asked = useDocuments()
  return (
    <Loaded asked={asked} heading="Documents">
      {({ documents, problem }) => (
        <Page name="Documents" heading="Documents">
          {problem && (
            <Alert>
              <strong>The shared Documents could not be read.</strong> {problem}. Fix the file and
              reload; until then no Application can be created.
            </Alert>
          )}
          {documents.length === 0 ? (
            <Note>No shared Documents yet.</Note>
          ) : (
            <ul id="shared-documents" className="border-t border-hair">
              {documents.map((document) => (
                <li
                  key={document.name}
                  className="flex flex-wrap items-baseline gap-x-6 gap-y-0.5 border-b border-hair py-3"
                >
                  <span className="basis-full font-label text-name font-semibold wrap-anywhere wide:flex-1 wide:basis-auto">
                    {document.name}
                  </span>
                  <span className="figures text-small text-ink-3">{kilobytes(document.size)}</span>
                  <span className="figures text-small text-ink-3" title={document.content_hash}>
                    Content hash {document.content_hash.slice(0, 12)}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <Add />
        </Page>
      )}
    </Loaded>
  )
}

function Add() {
  const [name, setName] = useState('')
  const adding = useChange(addDocument, { page: getDocumentsQueryKey(), what: 'Not added.' })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const file = new FormData(form).get('file') as File
    adding.mutate(
      { file, name },
      {
        onSuccess: () => {
          form.reset()
          setName('')
        },
      },
    )
  }

  return (
    <form onSubmit={submit} className="max-w-[720px] space-y-5 pt-4">
      <Heading>Add a shared Document</Heading>
      <Refused />
      <Input label="File" id="file" name="file" type="file" required />
      <Input
        label="Link it in as, optional"
        id="name"
        name="name"
        placeholder="the file's own name"
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <Note>
        Stored once, and linked into every Application created from now on. A name that is already
        taken moves to the new Document, and so does every Application holding it that was never
        sent; one that was sent keeps the one it had.
      </Note>
      <Button type="submit" busy={adding.isPending && 'Adding…'}>
        Add
      </Button>
    </form>
  )
}
