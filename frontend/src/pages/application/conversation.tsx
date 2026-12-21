import type { FormEvent, RefObject } from 'react'
import { flushSync } from 'react-dom'

import {
  type MessageAnswer,
  sayAboutLetter,
  sendAgain,
} from '../../api/generated'
import { type Draft, NOTHING_SAID, parts, uncite, written } from '../../lib/quote'
import { capitalised } from '../../lib/words'
import { Button, Turning } from '../../ui/button'
import { classes } from '../../ui/classes'
import { Composer, Writable } from '../../ui/field'
import { Alert, Note } from '../../ui/note'
import { isAnswer } from './new-answers'
import { Refused } from '../../ui/refusal'
import { useApplicationChange } from './change'
import { Part, type PartProps } from './page'
import { Quote } from './quote'

interface Writing {
  box: RefObject<HTMLTextAreaElement | null>
  draft: Draft
  onChange: (draft: Draft) => void
}

interface Props extends PartProps {
  /** How many answers there were when the page was last seen: whatever follows is new. */
  newSince: number
  /** What is being written, when anything can be said now. */
  message: Writing | null
}

export function Conversation({ held, at, newSince, message }: Props) {
  const { messages, problem, under_way, unanswered, reason, read_only } = held.letter
  let answers = 0
  return (
    <Part id="conversation" title="Conversation">
      {problem ? (
        <Alert>
          <strong>The Letter or its Conversation could not be read.</strong> {problem}. Fix it by hand
          and reload.
        </Alert>
      ) : messages.length === 0 ? (
        <Note>Nothing has been asked yet.</Note>
      ) : (
        <ol className="space-y-4 text-small">
          {messages.map((each, place) => {
            if (isAnswer(each)) answers += 1
            return (
              <Message key={place} message={each} isNew={isAnswer(each) && answers > newSince} />
            )
          })}
        </ol>
      )}
      {under_way && (
        <div role="status" aria-busy="true" className="flex gap-2.5 text-small text-ink-2">
          <span className="mt-1">
            <Turning />
          </span>
          <p>
            An answer is under way, which can take a few minutes. It shows here once it has come, and
            you may leave this page in the meantime.
          </p>
        </div>
      )}
      {!under_way && unanswered && (
        <>
          <Alert>No answer came{reason && `: ${reason}`}.</Alert>
          {!read_only && <SendAgain at={at} held={held} />}
        </>
      )}
      <Refused />
      {message && <Say held={held} at={at} message={message} />}
    </Part>
  )
}

function Message({ message, isNew }: { message: MessageAnswer; isNew: boolean }) {
  const { author, text, html, revision, note } = message
  if (note) return <li className="font-label text-ink-3">{text}</li>
  return (
    <li className={classes(isNew && 'border-l-3 border-accent pl-3')}>
      <p className="flex flex-wrap gap-x-3 font-label text-ink-3">
        {author === 'applicant' ? 'You' : 'Model'}
        {revision && (
          <span className="font-medium text-ink-2">Revision: {capitalised(revision)}</span>
        )}
        {isNew && <span className="font-semibold text-accent">New</span>}
      </p>
      {html === null ? (
        <div className="space-y-1.5">
          {parts(text).map((part, place) =>
            part.quote ? (
              <Quote key={place} passage={part.text} />
            ) : (
              <p key={place} className="whitespace-pre-wrap wrap-anywhere">
                {part.text}
              </p>
            ),
          )}
        </div>
      ) : (
        <div
          data-citable
          className="written-by-model wrap-anywhere"
          // Set by the service, which lets nothing but the Markdown through.
          dangerouslySetInnerHTML={{ __html: html }}
        />
      )}
    </li>
  )
}

function SendAgain({ at }: PartProps) {
  const sending = useApplicationChange(at, () => sendAgain(at.company, at.name))
  return (
    <>
      <Button busy={sending.isPending && 'Sending…'} onClick={() => sending.mutate()}>
        Send again
      </Button>
    </>
  )
}

function Say({ held, at, message: { box, draft, onChange } }: PartProps & { message: Writing }) {
  const sending = useApplicationChange(
    at,
    () => sayAboutLetter(at.company, at.name, { message: written(draft) }),
    { onDone: () => onChange(NOTHING_SAID) },
  )
  const { opening, passages } = draft

  function submit(event: FormEvent) {
    event.preventDefault()
    sending.mutate()
  }

  function say(place: number, said: string) {
    onChange({
      opening,
      passages: passages.map((each, at) => (at === place ? { ...each, said } : each)),
    })
  }

  return (
    <form onSubmit={submit} className="space-y-4 pt-2">
      <Composer
        id="message"
        label="Message"
        note={
          held.letter.revision_waits
            ? 'What should be different about the Revision that waits. A body in the answer takes its place.'
            : 'What the Letter should say, or what should be different about it.'
        }
      >
        {opening !== null && (
          <Writable
            ref={passages.length === 0 ? box : undefined}
            id="message"
            required={passages.length === 0}
            tall={passages.length === 0}
            value={opening}
            onChange={(event) => onChange({ opening: event.target.value, passages })}
          />
        )}
        {passages.map(({ passage, said }, place) => (
          <div key={place} className="space-y-1">
            <Quote
              passage={passage}
              onRemove={() => {
                flushSync(() => onChange(uncite(draft, place)))
                box.current?.focus()
              }}
            />
            <Writable
              ref={place === passages.length - 1 ? box : undefined}
              id={opening === null && place === 0 ? 'message' : undefined}
              aria-label="About this passage"
              placeholder="Add a comment, optional"
              value={said}
              onChange={(event) => say(place, event.target.value)}
            />
          </div>
        ))}
      </Composer>
      <Button type="submit" busy={sending.isPending && 'Sending…'}>
        Send
      </Button>
    </form>
  )
}
