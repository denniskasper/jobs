import { getRouteApi, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useCallback, useState } from 'react'

import { create, useShell } from '../api/generated'
import { bookmarkButton } from '../lib/bookmark'
import { inFolder } from '../lib/folder'
import { useChange } from '../lib/query'
import { Button } from '../ui/button'
import { Input, Textarea } from '../ui/field'
import { Note } from '../ui/note'
import { Page } from '../ui/page'
import { Refused, Refusing, useReport } from '../ui/refusal'

const route = getRouteApi('/applications/new')

export function NewApplicationPage() {
  const { notFilledIn } = route.useLoaderData()
  return (
    <Refusing initial={notFilledIn && { what: 'Not filled in.', why: notFilledIn.message }}>
      <NewApplication />
    </Refusing>
  )
}

function NewApplication() {
  const { filledIn } = route.useLoaderData()
  const report = useReport()
  const { cut } = route.useSearch()
  const { data: shell } = useShell()
  const navigate = useNavigate()
  const [entered, setEntered] = useState(filledIn)
  const creating = useChange(create, {
    onDone: ({ folder, created, text }) =>
      void navigate({
        to: '/applications/$company/$name',
        params: inFolder(folder),
        search: created ? {} : { again: '1' },
        state: { text },
      }),
    onRefused: (why) =>
      // It is there all the same, so the form is done with.
      why.written
        ? void navigate({ to: '/', state: { notCommitted: why.message } })
        : report({ what: 'Not done.', why: why.message }),
  })

  function field(name: 'company' | 'role' | 'link' | 'deadline' | 'text') {
    return {
      id: name,
      name,
      value: entered[name],
      onChange: ({ target }: { target: { value: string } }) =>
        setEntered((before) => ({ ...before, [name]: target.value })),
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    creating.mutate(entered)
  }

  return (
    <Page name="New Application" heading="New Application">
      <form onSubmit={submit} className="max-w-[720px] space-y-5">
        <Refused />
        <Input label="Company" required {...field('company')} />
        <Input label="Role" required {...field('role')} />
        <Input
          label="Link to the Posting, optional"
          type="url"
          inputMode="url"
          autoComplete="off"
          {...field('link')}
        />
        <Input label="Deadline, optional" type="date" {...field('deadline')} />
        <Textarea
          label="The Posting's text, optional"
          lines={10}
          note={
            cut !== undefined &&
            'The selection was cut to fit in an address: what came after this is missing. Paste the rest if you want it kept.'
          }
          {...field('text')}
        />
        <Note>
          Starts at To do, dated <span className="figures">{shell?.today}</span>. With a link or a
          text it holds the Posting as you brought it in; with neither, it holds no Posting. Nothing
          is fetched.
        </Note>
        <Button type="submit" busy={creating.isPending && 'Creating…'}>
          Create
        </Button>
      </form>
      <BringIn />
    </Page>
  )
}

function BringIn() {
  // React refuses to set a `javascript:` address, which is what a bookmark button is.
  const link = useCallback((here: HTMLAnchorElement | null) => {
    here?.setAttribute('href', bookmarkButton(`${location.origin}/applications/new`))
  }, [])
  return (
    <Note className="border-t border-hair pt-5">
      Drag{' '}
      <a ref={link} id="bookmark" className="font-semibold text-accent underline">
        Bring in
      </a>{' '}
      to your bookmarks bar: pressed on a Posting's page, it opens this form with that page's title,
      address and the text you selected.
    </Note>
  )
}
