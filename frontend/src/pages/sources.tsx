import { useQueryClient } from '@tanstack/react-query'
import { Link, getRouteApi } from '@tanstack/react-router'
import { type FormEvent, useEffect, useRef, useState } from 'react'

import {
  type RegistrationAnswer,
  type SourceRow,
  type SourcesPage as Listing,
  clearRegistration,
  getShellQueryKey,
  getSourcesQueryKey,
  pollAll,
  registerSource,
  registrationsSeen,
  sources as askForSources,
  useSources,
} from '../api/generated'
import { useAskAgain } from '../lib/ask-again'
import { useChange } from '../lib/query'
import { capitalised, counted, minute } from '../lib/words'
import { Badge, HEALTH, REGISTRATION } from '../ui/badge'
import { Button } from '../ui/button'
import { Input } from '../ui/field'
import { Note, Refused, Status, Unreadables } from '../ui/note'
import { Heading, Page } from '../ui/page'
import { Loaded } from './loaded'

const route = getRouteApi('/sources')
const PAGE = getSourcesQueryKey()

export function SourcesPage() {
  const asked = useSources()
  return (
    <Loaded asked={asked} heading="Sources">
      {(listing) => <SourceList listing={listing} />}
    </Loaded>
  )
}

function SourceList({ listing }: { listing: Listing }) {
  const { sources, problems, registrations } = listing
  const client = useQueryClient()
  const polling = useChange(pollAll, { page: PAGE })
  const going = registrations.some((each) => !each.ended)
  useAskAgain(going && !polling.isPending, askForSources, (answer) => {
    client.setQueryData(PAGE, answer)
    void client.invalidateQueries({ queryKey: getShellQueryKey() })
  })
  useSeen(registrations, going)

  return (
    <Page
      name="Sources"
      heading="Sources"
      actions={
        sources.length > 0 && (
          <Button busy={polling.isPending && 'Polling…'} onClick={() => polling.mutate()}>
            Poll all now
          </Button>
        )
      }
    >
      {polling.isPending && (
        <Status>Walking every enabled Source in turn. This can take a few minutes.</Status>
      )}
      <Refused why={polling.error} />
      <Unreadables
        files={problems}
        one="Source file"
        several="Source files"
        remedy="Fix the file and reload."
        name={({ name }) => (
          <Link to="/sources/$name" params={{ name }}>
            {name}
          </Link>
        )}
      />
      {sources.length === 0 ? (
        <Note>No Sources yet.</Note>
      ) : (
        <ul id="sources" className="border-t border-hair">
          {sources.map((source) => (
            <Row key={source.name} source={source} />
          ))}
        </ul>
      )}
      <Register registrations={registrations} />
    </Page>
  )
}

/** Tells the service which Registrations were seen to have ended, once somebody has had this page
 * in front of them. One that ended in a Source is then gone the next time the list is asked for,
 * so what the page brings in by itself does not count while it still asks again: it would be gone
 * within seconds. */
function useSeen(registrations: RegistrationAnswer[], going: boolean) {
  const client = useQueryClient()
  const firstLook = useRef(true)
  const ended = registrations
    .filter((each) => each.ended)
    .map((each) => each.identifier)
    .join()
  useEffect(() => {
    const counts = firstLook.current || !going
    firstLook.current = false
    if (!ended || !counts) return
    async function tell() {
      if (document.visibilityState !== 'visible') return
      document.removeEventListener('visibilitychange', tell)
      await registrationsSeen({ identifiers: ended.split(',').map(Number) }).catch(() => null)
      void client.invalidateQueries({ queryKey: getShellQueryKey() })
      // The next look at the list asks for it anew, but nothing goes from under whoever reads it.
      void client.invalidateQueries({ queryKey: PAGE, refetchType: 'none' })
    }
    document.addEventListener('visibilitychange', tell)
    void tell()
    return () => document.removeEventListener('visibilitychange', tell)
  }, [ended, going, client])
}

function Row({ source }: { source: SourceRow }) {
  const { name, title, enabled, not_pollable, hops, strategy, keeps, health, poll } = source
  return (
    <li className="relative grid gap-x-8 gap-y-1.5 border-b border-hair py-3.5 hover:bg-hair-soft wide:grid-cols-[minmax(0,5fr)_minmax(0,4fr)_auto]">
      <div>
        <Link
          to="/sources/$name"
          params={{ name }}
          className="font-label text-name font-semibold wrap-anywhere decoration-accent decoration-[1.5px] underline-offset-4 before:absolute before:inset-0 hover:underline"
        >
          {title}
        </Link>
        <Note>
          Reached by {counted(hops, 'hop', 'hops')}, {strategy}
        </Note>
      </div>
      <Note>Keeps {keeps.length > 0 ? keeps.join('; ') : 'everything'}</Note>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 wide:w-60 wide:flex-col wide:items-start">
        <span className="flex gap-5">
          {!enabled ? (
            <Badge tone="past">Disabled</Badge>
          ) : not_pollable ? (
            <Badge tone="attention">Cannot be polled</Badge>
          ) : (
            <Badge tone="waiting">Enabled</Badge>
          )}
          {health && <Badge tone={HEALTH[health.condition].tone}>{HEALTH[health.condition].label}</Badge>}
        </span>
        <span className="figures text-small text-ink-3">
          {poll
            ? `${minute(poll.polled)}, ${counted(poll.postings, 'Posting', 'Postings')}`
            : 'Never polled'}
        </span>
      </div>
      {enabled && not_pollable && <Note className="col-span-full">{not_pollable}.</Note>}
      {health?.reason && (
        <Note className="col-span-full">
          {capitalised(health.condition)}: {health.reason}.
        </Note>
      )}
    </li>
  )
}

function Register({ registrations }: { registrations: RegistrationAnswer[] }) {
  const search = route.useSearch()
  const navigate = route.useNavigate()
  const [entered, setEntered] = useState({ url: '', label: '', rule: '', ...search })
  const registering = useChange(registerSource, {
    page: PAGE,
    onDone: () => {
      setEntered({ url: '', label: '', rule: '' })
      void navigate({ search: {}, replace: true })
    },
  })

  function field(name: 'url' | 'label' | 'rule') {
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
    registering.mutate(entered)
  }

  return (
    <section aria-labelledby="register" className="max-w-[720px] space-y-5 pt-4">
      <Heading id="register">Register a Source</Heading>
      {registrations.length > 0 && (
        <ul id="registrations" className="border-t border-hair">
          {registrations.map((registration) => (
            <Registration
              key={registration.identifier}
              registration={registration}
              onTryAgain={({ url, label, rule }) => {
                setEntered({ url, label, rule })
                document.getElementById('url')?.focus()
              }}
            />
          ))}
        </ul>
      )}
      <form onSubmit={submit} className="space-y-5">
        <Refused what="Not registered." why={registering.error} />
        <Input label="URL" type="url" required placeholder="https://…" {...field('url')} />
        <Input label="Label, optional" {...field('label')} />
        <Input
          label="Keep only, in your own words, optional"
          placeholder="only positions whose reference number ends in M8"
          {...field('rule')}
        />
        <Note>
          The URL is explored once, in the background, which takes about half a minute and asks a
          model. You may leave this page in the meantime. Polling never asks a model.
        </Note>
        <Button type="submit" busy={registering.isPending && 'Registering…'}>
          Register
        </Button>
      </form>
    </section>
  )
}

interface RegistrationProps {
  registration: RegistrationAnswer
  onTryAgain: (registration: RegistrationAnswer) => void
}

function Registration({ registration, onTryAgain }: RegistrationProps) {
  const { identifier, title, state, under_way_for, ahead, source, said, to_be_cleared } = registration
  const clearing = useChange(() => clearRegistration(identifier), { page: PAGE })
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-b border-hair py-2.5">
      <span className="font-label font-semibold wrap-anywhere">{title}</span>
      <Badge tone={REGISTRATION[state].tone}>{REGISTRATION[state].label}</Badge>
      {under_way_for !== null && (
        <span className="figures text-small text-ink-2">for {under_way_for}</span>
      )}
      {state === 'waiting' && (
        <span className="text-small text-ink-2">{ahead ? `${ahead} ahead` : 'next in line'}</span>
      )}
      {source && (
        <Link to="/sources/$name" params={{ name: source }}>
          Check its config
        </Link>
      )}
      {(state === 'refused' || to_be_cleared) && (
        <span className="ml-auto flex gap-2">
          {state === 'refused' && (
            <Button look="small" onClick={() => onTryAgain(registration)}>
              Try again
            </Button>
          )}
          {to_be_cleared && (
            <Button
              look="small"
              aria-label={`Clear ${title}`}
              busy={clearing.isPending && 'Clearing…'}
              onClick={() => clearing.mutate()}
            >
              Clear
            </Button>
          )}
        </span>
      )}
      {to_be_cleared && <Note className="basis-full">{said}</Note>}
      {clearing.error && <Refused why={clearing.error} />}
    </li>
  )
}
