import { useMutation } from '@tanstack/react-query'
import { getRouteApi } from '@tanstack/react-router'
import { type FormEvent, type ReactNode, useState } from 'react'

import {
  type KeptPostingRow,
  type RederivationAnswer,
  type SourcePage as Found,
  acceptRederived,
  getSourceQueryKey,
  pollSource,
  rederiveSource,
  saveSourceText,
  setSourceEnabled,
  useSource,
} from '../api/generated'
import { useChange } from '../lib/query'
import { capitalised, counted, day, minute } from '../lib/words'
import { Badge, HEALTH } from '../ui/badge'
import { Button } from '../ui/button'
import { classes } from '../ui/classes'
import { Textarea } from '../ui/field'
import { Alert, Note, Refused, Status, Unreadables } from '../ui/note'
import { Heading, Page } from '../ui/page'
import { Loaded } from './loaded'
import { Outward } from './proposals'

const route = getRouteApi('/sources/$name')

export function SourcePage() {
  const { name } = route.useParams()
  const asked = useSource(name)
  return (
    <Loaded asked={asked} heading={name}>
      {(found) => <SourceView key={name} found={found} />}
    </Loaded>
  )
}

function SourceView({ found }: { found: Found }) {
  const { name, source, problem, poll } = found
  const page = getSourceQueryKey(name)
  const polling = useChange(() => pollSource(name), { page })
  const enabling = useChange((enabled: boolean) => setSourceEnabled(name, { enabled }), { page })
  // Shown and not kept: nothing is written until the difference is accepted.
  const deriving = useMutation({ mutationFn: () => rederiveSource(name) })
  const accepting = useChange(
    ({ proposed, base }: RederivationAnswer) => acceptRederived(name, { proposed, base }),
    { page, onDone: () => deriving.reset() },
  )
  const title = source?.title ?? name

  return (
    <Page
      name={title}
      heading={title}
      actions={
        source && (
          <>
            {source.enabled && !source.not_pollable && (
              <Button busy={polling.isPending && 'Polling…'} onClick={() => polling.mutate()}>
                Poll now
              </Button>
            )}
            <Button
              look="quiet"
              busy={deriving.isPending && 'Deriving…'}
              onClick={() => deriving.mutate()}
            >
              Derive again
            </Button>
            <Button
              look="quiet"
              busy={enabling.isPending && (source.enabled ? 'Disabling…' : 'Enabling…')}
              onClick={() => enabling.mutate(!source.enabled)}
            >
              {source.enabled ? 'Disable' : 'Enable'}
            </Button>
          </>
        )
      }
    >
      {deriving.isPending && (
        <Status>Exploring the site again. Nothing is written until you accept the difference.</Status>
      )}
      <Refused why={polling.error ?? enabling.error ?? deriving.error ?? accepting.error} />
      {problem && (
        <Alert>
          <strong>This Source cannot be read.</strong> {problem}. Fix it below.
        </Alert>
      )}
      {deriving.data && (
        <Rederivation
          rederivation={deriving.data}
          accepting={accepting.isPending}
          onAccept={accepting.mutate}
          onReject={deriving.reset}
        />
      )}
      {source && <Card found={found} />}
      {poll && poll.errors.length > 0 && (
        <Alert>
          <p>
            <strong>The last poll could not read everything.</strong>
          </p>
          <ul className="mt-1.5 list-disc pl-5">
            {poll.errors.map(({ url, reason }) => (
              <li key={`${url} ${reason}`}>
                {url && `${url}: `}
                {reason}
              </li>
            ))}
          </ul>
        </Alert>
      )}
      <Unreadables
        files={found.posting_problems}
        one="Posting file"
        several="Posting files"
        remedy="Fix the file by hand and reload."
      />
      {found.postings.length > 0 && (
        <ul id="postings" className="border-t border-hair">
          {found.postings.map((posting) => (
            <Posting key={posting.name} posting={posting} />
          ))}
        </ul>
      )}
      {/* The file as it is on disk, taken up anew whenever something else than this field wrote it. */}
      <Config key={found.text} name={name} text={found.text} />
    </Page>
  )
}

interface RederivationProps {
  rederivation: RederivationAnswer
  accepting: boolean
  onAccept: (rederivation: RederivationAnswer) => void
  onReject: () => void
}

function Rederivation({ rederivation, accepting, onAccept, onReject }: RederivationProps) {
  const { difference, same_way } = rederivation
  return (
    <section id="rederivation" className="space-y-4">
      <Heading>The config, derived again</Heading>
      {difference.length === 0 ? (
        <Note>
          Deriving the config again came to the file as it is. There is nothing to accept.
        </Note>
      ) : (
        <>
          <Note>
            {same_way &&
              'The Postings would be reached and read the way they already are, so whatever is wrong with this Source is not its config. '}
            Nothing has been written. The file changes only if you accept the difference below; what
            the file held that a config cannot carry, a comment above all, is lost with it.
          </Note>
          <pre className="rounded-sheet border border-hair bg-sheet p-4 font-code text-fine whitespace-pre-wrap wrap-anywhere text-ink-2">
            {difference.map((line, at) => {
              const Kind = line.startsWith('-') ? 'del' : line.startsWith('+') ? 'ins' : 'span'
              return (
                <Kind
                  // biome-ignore lint: a line has nothing to be told from another by but its place
                  key={at}
                  className={classes(
                    'block no-underline',
                    Kind === 'del' && 'text-strike',
                    Kind === 'ins' && 'text-accent',
                  )}
                >
                  {line || ' '}
                </Kind>
              )
            })}
          </pre>
          <div className="flex gap-2.5">
            <Button busy={accepting && 'Accepting…'} onClick={() => onAccept(rederivation)}>
              Accept
            </Button>
            <Button look="quiet" disabled={accepting} onClick={onReject}>
              Reject
            </Button>
          </div>
        </>
      )}
    </section>
  )
}

/** What is known of the Source, on a sheet of its own. */
function Card({ found: { source, health, poll } }: { found: Found }) {
  if (!source) return null
  const { derived, model, config_schema } = source.provenance
  return (
    <dl className="grid gap-x-10 gap-y-4 rounded-sheet border border-hair bg-sheet p-5 shadow-lift wide:grid-cols-2 wide:p-6">
      <Field name="URL">
        <Outward to={source.url}>{source.url}</Outward>
      </Field>
      <Field name="Polling">
        {!source.enabled
          ? 'Disabled. Everything kept for it stays.'
          : source.not_pollable
            ? `Cannot be polled: ${source.not_pollable}.`
            : 'Enabled'}
      </Field>
      {health && (
        <Field name="Health">
          <Badge tone={HEALTH[health.condition].tone}>{HEALTH[health.condition].label}</Badge>
          {health.reason && <span className="block">{capitalised(health.reason)}.</span>}
        </Field>
      )}
      <Field name="Last poll">
        {poll
          ? `${minute(poll.polled)}: ${counted(poll.postings, 'Posting', 'Postings')}${
              poll.rejected ? ` and ${poll.rejected} removed by this Source's filter rules` : ''
            }, ${poll.new} new, ${poll.changed} changed.`
          : 'Never polled.'}
      </Field>
      <Field name="Derived">
        {[
          derived ? minute(derived) : 'by hand',
          model && `by ${model}`,
          config_schema !== null && `config schema ${config_schema}`,
        ]
          .filter(Boolean)
          .join(', ')}
      </Field>
      {source.contacts.length > 0 && <Field name="Contacts">{source.contacts.join(', ')}</Field>}
    </dl>
  )
}

function Field({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="font-label text-fine text-ink-3">{name}</dt>
      <dd className="figures text-small wrap-anywhere">{children}</dd>
    </div>
  )
}

function Posting({ posting }: { posting: KeptPostingRow }) {
  const { company, role, url, location, deadline, expired, first_seen, last_seen, rejected } = posting
  return (
    <li className="grid gap-x-8 gap-y-1 border-b border-hair py-3 wide:grid-cols-[minmax(0,1fr)_auto]">
      <div className="wrap-anywhere">
        <p className="font-label text-name font-semibold">{company}</p>
        <p>
          <Outward to={url}>{role}</Outward>
        </p>
        {location && <p className="text-small text-ink-2">{location}</p>}
        {rejected && <Note>Removed by this Source's filter rules: {rejected}.</Note>}
      </div>
      <div className="figures flex flex-wrap gap-x-5 text-small text-ink-3 wide:flex-col wide:items-end">
        {deadline && (
          <span className="inline-flex gap-2">
            Deadline {deadline}
            {expired && <Badge tone="past">Expired</Badge>}
          </span>
        )}
        {first_seen && <span>First seen {day(first_seen)}</span>}
        {last_seen && <span>Last seen {day(last_seen)}</span>}
      </div>
    </li>
  )
}

function Config({ name, text }: { name: string; text: string }) {
  const [edited, setEdited] = useState(text)
  const saving = useChange(() => saveSourceText(name, { text: edited }), {
    page: getSourceQueryKey(name),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    saving.mutate()
  }

  return (
    <form onSubmit={submit} className="space-y-4 pt-2">
      <Refused why={saving.error} />
      <Textarea
        code
        id="text"
        name="text"
        label={`sources/${name}.yaml`}
        lines={12}
        spellCheck={false}
        value={edited}
        onChange={(event) => setEdited(event.target.value)}
        note="The file is the Source. An edit takes effect at the next poll; nothing is derived again."
      />
      <Button type="submit" busy={saving.isPending && 'Saving…'}>
        Save
      </Button>
    </form>
  )
}
