import { Link, getRouteApi, useLocation } from '@tanstack/react-router'
import { useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useRef, useState } from 'react'
import { flushSync } from 'react-dom'

import {
  type ApplicationPage as Held,
  application as askForApplication,
  getApplicationQueryKey,
  useApplication,
} from '../../api/generated'
import { useAskAgain } from '../../lib/ask-again'
import { cited } from '../../lib/quote'
import { Badge, STATUS } from '../../ui/badge'
import { ButtonLink } from '../../ui/button'
import { Note } from '../../ui/note'
import { Heading, Page } from '../../ui/page'
import { Refusing } from '../../ui/refusal'
import { Loaded } from '../loaded'
import { Cite } from './cite'
import { Conversation } from './conversation'
import { Documents } from './documents'
import { Letter } from './letter'
import { useNewAnswers } from './new-answers'
import { Packet, Submissions } from './packet'
import { Posting } from './posting'

const route = getRouteApi('/applications/$company/$name')

export function ApplicationPage() {
  const { company, name } = route.useParams()
  const asked = useApplication(company, name)
  return (
    <Loaded asked={asked} heading="Application">
      {(held) => <Application key={held.folder} held={held} at={{ company, name }} />}
    </Loaded>
  )
}

/** Where an Application is, for what asks something of it. */
export interface At {
  company: string
  name: string
}

/** What each part of the page is handed: the Application, and where to put what became of it. */
export interface PartProps {
  held: Held
  at: At
}

function Application({ held, at }: PartProps) {
  const { letter } = held
  const { view, again } = route.useSearch()
  const broughtAlong = useLocation({ select: ({ state }) => state.text })
  const client = useQueryClient()
  useAskAgain(
    letter.under_way,
    () => askForApplication(at.company, at.name),
    (answer) => client.setQueryData(getApplicationQueryKey(at.company, at.name), answer),
  )
  const { since, unseen } = useNewAnswers(held.folder, letter.messages)

  // The message lives here and not in its box, which goes while an answer is under way, and into
  // which a passage from anywhere on the page can be cited.
  const [message, setMessage] = useState('')
  const box = useRef<HTMLTextAreaElement>(null)
  const canSay = !letter.read_only && !letter.problem && !letter.under_way

  function cite(passage: string) {
    const after = cited(message, passage)
    flushSync(() => setMessage(after))
    box.current?.focus()
    box.current?.setSelectionRange(after.length, after.length)
  }

  const submitted = held.submissions.length > 0 || held.submissions_problem !== null
  return (
    <Page
      name={`${held.role}, ${held.company}`}
      heading={held.role}
      record
      byline={
        <p className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <span className="basis-full font-label text-name font-medium wide:basis-auto">
            {held.company}
          </span>
          <Badge tone={STATUS[held.status].tone}>{STATUS[held.status].label}</Badge>
          <span className="figures text-small text-ink-2">since {held.date}</span>
        </p>
      }
      marked={unseen}
    >
      <nav
        aria-label="On this page"
        className="sticky top-0 z-10 -mx-4 flex gap-5 overflow-x-auto border-b border-hair bg-ground px-4 [scrollbar-width:none] wide:mx-0 wide:px-0 desk:hidden"
      >
        <Jump to="posting">Posting</Jump>
        <Jump to="documents">Documents</Jump>
        <Jump to="packet">Packet</Jump>
        {submitted && <Jump to="submissions">Submissions</Jump>}
        <Jump to="letter">Letter</Jump>
        <Jump to="conversation">Conversation</Jump>
      </nav>
      <div
        data-wide
        className="grid grid-cols-[minmax(0,1fr)] gap-10 desk:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_minmax(0,1fr)] desk:gap-8 broad:grid-cols-[minmax(0,1fr)_minmax(0,2fr)_minmax(0,1fr)] broad:gap-10"
      >
        <div className="space-y-10">
          <Posting
            held={held}
            at={at}
            again={again !== undefined}
            broughtAlong={broughtAlong ?? ''}
          />
          <Documents held={held} at={at} />
          <Packet held={held} at={at} />
          {submitted && <Submissions held={held} at={at} />}
        </div>
        <Letter held={held} at={at} previewed={view === 'preview'} />
        <Conversation
          held={held}
          at={at}
          newSince={since}
          message={canSay ? { box, text: message, onChange: setMessage } : null}
        />
      </div>
      <DangerZone held={held} at={at} />
      {canSay && <Cite onCite={cite} />}
    </Page>
  )
}

function Jump({ to, children }: { to: string; children: string }) {
  return (
    <Link
      to="."
      search
      hash={to}
      activeOptions={{ includeHash: true }}
      className="flex min-h-11 flex-none items-center font-label text-small font-medium text-ink-2 hover:text-ink"
    >
      {children}
    </Link>
  )
}

interface SectionProps {
  id: string
  title: string
  children: ReactNode
}

/** One part of the page, and where a link to it leads: under the links, not behind them. */
export function Part({ id, title, children }: SectionProps) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-16 space-y-4 desk:scroll-mt-6">
      <Heading id={`${id}-title`} className="border-b border-hair pb-1.5">
        {title}
      </Heading>
      <Refusing>{children}</Refusing>
    </section>
  )
}

function DangerZone({ held, at }: PartProps) {
  return (
    <section
      id="danger"
      aria-labelledby="danger-title"
      className="mt-16 space-y-3.5 border-t-2 border-strike pt-3.5"
    >
      <h2 id="danger-title" className="font-label text-name font-semibold text-strike">
        Danger zone
      </h2>
      {held.sent ? (
        <Note>
          This Application was sent, so it cannot be deleted: what went out to whom stays. Set it to
          Closed instead.
        </Note>
      ) : held.letter.under_way ? (
        <Note>
          An answer about its Letter is under way, so this Application cannot be deleted yet: try
          again once the answer is in.
        </Note>
      ) : (
        <>
          <Note>
            For an Application that should never have existed: it goes, with all it holds, and the
            data repository's history is the only place it can be found again.
          </Note>
          <ButtonLink look="quiet" to="/applications/$company/$name/delete" params={at}>
            Delete this Application…
          </ButtonLink>
        </>
      )}
    </section>
  )
}
