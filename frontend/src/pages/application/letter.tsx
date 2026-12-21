import { Link } from '@tanstack/react-router'
import { type FormEvent, type ReactNode, useState } from 'react'

import {
  type ApplicationPage as Held,
  type SpanAnswer,
  acceptRevision,
  askForLetter,
  editLetter,
  rejectRevision,
} from '../../api/generated'
import { fileOf } from '../../lib/folder'
import { Button } from '../../ui/button'
import { classes } from '../../ui/classes'
import { Disclosure } from '../../ui/disclosure'
import { Textarea } from '../../ui/field'
import { Alert, Note, Status } from '../../ui/note'
import { Refused } from '../../ui/refusal'
import { useApplicationChange } from './change'
import { Part, type PartProps } from './page'

interface Props extends PartProps {
  /** Whether a waiting Revision is to be seen as the PDF it would make. */
  previewed: boolean
}

export function Letter({ held, at, previewed }: Props) {
  const { letter, takes_text } = held
  return (
    <Part id="letter" title="Letter">
      {letter.problem ? (
        <Alert>
          <strong>The Letter could not be read.</strong> See the Conversation.
        </Alert>
      ) : letter.revision_waits ? (
        <Revision held={held} at={at} previewed={previewed} />
      ) : letter.letter ? (
        <AsItStands held={held} />
      ) : (
        <NoneYet held={held} at={at} />
      )}
      <Refused />
      {takes_text && (
        <Status>
          The Posting has no text, so a Letter is written without it.{' '}
          <Link to="." search hash="posting-text" className="text-accent underline underline-offset-2">
            Give the Posting its text
          </Link>{' '}
          first if you have it.
        </Status>
      )}
      {letter.read_only ? (
        <Status>{letter.read_only}</Status>
      ) : (
        letter.missing.map((sentence) => <Status key={sentence}>{sentence}</Status>)
      )}
      {!letter.read_only && <ByHand held={held} at={at} />}
    </Part>
  )
}

/** The one sheet that lies on the desk, and the one thing here that is set like a letter. */
function Sheet({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      data-citable
      className={classes(
        'rounded-sheet border border-hair bg-sheet px-5 pt-6 pb-8 font-letter text-letter wrap-anywhere text-ink shadow-lift wide:px-10 wide:pt-9 wide:pb-10',
        className,
      )}
    >
      {children}
    </div>
  )
}

interface PdfProps {
  title: string
  address: string
  /** What the PDF is made from: when it changes, the PDF is asked for again. */
  madeFrom: string
}

function Pdf({ title, address, madeFrom }: PdfProps) {
  return (
    <>
      <iframe
        key={madeFrom}
        title={title}
        src={address}
        className="block aspect-[210/297] w-full border border-hair bg-paper shadow-lift"
      />
      {/* A phone's browser often shows no PDF inside a page. */}
      <Note>
        <a href={address} target="_blank" rel="noreferrer">
          Open the PDF
        </a>
      </Note>
    </>
  )
}

function AsItStands({ held }: { held: Held }) {
  const { folder, letter, address, no_letter_printer } = held
  const text = <Sheet className="whitespace-pre-wrap">{letter.letter}</Sheet>
  if (no_letter_printer) {
    return (
      <>
        {text}
        <Status>{no_letter_printer}</Status>
      </>
    )
  }
  return (
    <>
      <Pdf
        title="The Letter as a PDF"
        address={fileOf(folder, 'letter.pdf')}
        madeFrom={`${letter.letter}\n${address}`}
      />
      <Note>
        The Letter as the PDF it makes today, built as you look at it and kept nowhere.
      </Note>
      <Disclosure label="Read as text">{text}</Disclosure>
    </>
  )
}

function NoneYet({ held: { letter }, at }: PartProps) {
  const asking = useApplicationChange(at, () => askForLetter(at.company, at.name))
  return (
    <>
      <Note>There is no Letter yet.</Note>
      {letter.first_version_can_be_asked_for && (
        <Button busy={asking.isPending && 'Asking…'} onClick={() => asking.mutate()}>
          Ask for a first version
        </Button>
      )}
    </>
  )
}

function Revision({ held, at, previewed }: Props) {
  const { letter, no_letter_printer } = held
  const accepting = useApplicationChange(at, () => acceptRevision(at.company, at.name))
  const rejecting = useApplicationChange(at, () => rejectRevision(at.company, at.name))
  const deciding = accepting.isPending || rejecting.isPending
  return (
    <>
      <nav aria-label="The waiting Revision" className="flex gap-6 border-b border-hair">
        <View on={!previewed} search={{}}>Difference</View>
        <View on={previewed} search={{ view: 'preview' }}>Preview</View>
      </nav>
      {previewed && !no_letter_printer ? (
        <Preview held={held} />
      ) : (
        <>
          {previewed && <Status>{no_letter_printer}</Status>}
          {letter.first_version ? (
            <FirstVersion paragraphs={letter.first_version} decided={letter.read_only !== null} />
          ) : (
            <Difference paragraphs={letter.difference ?? []} decided={letter.read_only !== null} />
          )}
        </>
      )}
      {!letter.read_only && (
        <div className="flex gap-2.5 *:flex-1 wide:*:flex-none">
          <Button
            busy={accepting.isPending && 'Accepting…'}
            disabled={deciding}
            onClick={() => accepting.mutate()}
          >
            Accept
          </Button>
          <Button
            look="quiet"
            busy={rejecting.isPending && 'Rejecting…'}
            disabled={deciding}
            onClick={() => rejecting.mutate()}
          >
            Reject
          </Button>
        </div>
      )}
    </>
  )
}

/** One of the two ways to look at a Revision. Each has an address, and leaves the page where it
 * was scrolled to. */
interface ViewProps {
  on: boolean
  search: { view?: string }
  children: string
}

function View({ on, search, children }: ViewProps) {
  return (
    <Link
      to="."
      search={search}
      replace
      resetScroll={false}
      activeOptions={{ exact: true, includeSearch: true }}
      aria-current={on ? 'true' : undefined}
      className={classes(
        '-mb-px flex min-h-11 items-center border-b-[3px] font-label text-body hover:text-ink wide:min-h-9',
        on ? 'border-ink font-semibold text-ink' : 'border-transparent font-medium text-ink-3',
      )}
    >
      {children}
    </Link>
  )
}

function Preview({ held: { folder, letter, address } }: { held: Held }) {
  return (
    <>
      <Pdf
        title="The waiting Revision as a PDF"
        address={fileOf(folder, 'letter', 'revision.pdf')}
        madeFrom={`${JSON.stringify(letter.difference ?? letter.first_version)}\n${address}`}
      />
      <Note>
        {letter.read_only
          ? 'A Revision was waiting when the Status changed, and stays undecided. This is the PDF it would make today, built as you look at it and kept nowhere.'
          : 'A Revision is waiting. This is the PDF it would make today, built as you look at it and kept nowhere, and the Letter stays as it is until you accept.'}
      </Note>
    </>
  )
}

/** Everything in a first version is new, so marking it would say nothing: it is set as it will
 * read. */
function FirstVersion({ paragraphs, decided }: { paragraphs: string[]; decided: boolean }) {
  return (
    <>
      <Note>
        {decided
          ? 'A first version was waiting when the Status changed, and stays undecided.'
          : 'A first version is waiting. It reads here as it will in the Letter, and the Letter stays empty until you accept.'}
      </Note>
      <Sheet className="written-by-model">
        {paragraphs.map((paragraph, place) => (
          // Set by the service, which lets nothing but the Markdown through.
          <p
            key={place}
            className="whitespace-pre-wrap"
            dangerouslySetInnerHTML={{ __html: paragraph }}
          />
        ))}
      </Sheet>
    </>
  )
}

const CHANGED = { added: 'ins', removed: 'del', same: 'span' } as const

/** A Revision read the way a marked-up page is: what it writes in is in ink, and what it strikes
 * out is struck out in red pencil. */
function Difference({ paragraphs, decided }: { paragraphs: SpanAnswer[][]; decided: boolean }) {
  return (
    <>
      <Note>
        {decided
          ? 'A Revision was waiting when the Status changed, and stays undecided. What it adds is marked, what it removes is struck through.'
          : 'A Revision is waiting. What it adds is marked, what it removes is struck through, and the Letter stays as it is until you accept.'}
      </Note>
      <Sheet className="space-y-[1em]">
        {paragraphs.map((spans, place) => (
          <p key={place} className="whitespace-pre-wrap">
            {spans.map(({ change, text }, at) => {
              const Marked = CHANGED[change]
              return (
                <Marked
                  key={at}
                  className={classes(
                    change === 'added' && 'text-accent decoration-1 underline-offset-3',
                    change === 'removed' && 'text-strike decoration-1',
                  )}
                >
                  {text}
                </Marked>
              )
            })}
          </p>
        ))}
      </Sheet>
    </>
  )
}

function ByHand({ held: { letter }, at }: PartProps) {
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState<{ over: string; text: string } | null>(null)
  // What was typed over a Letter that is another by now is done with, so that it is never saved
  // over that one. While the Letter cannot be read, it is all there is.
  const edited = typed && (letter.problem || typed.over === letter.letter) ? typed.text : null
  const body = edited ?? letter.letter
  const saving = useApplicationChange(at, () => editLetter(at.company, at.name, { body }), {
    onDone: () => {
      setTyped(null)
      setOpen(false)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    saving.mutate()
  }

  if (letter.problem && edited === null) return null
  return (
    <Disclosure
      label="Edit by hand"
      data-by-hand
      open={open}
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <form onSubmit={submit} className="space-y-4">
        <Textarea
          id="body"
          label="The body, as Markdown"
          lines={12}
          autoComplete="off"
          value={body}
          onChange={(event) => {
            const over = typed && letter.problem ? typed.over : letter.letter
            setTyped({ over, text: event.target.value })
          }}
          note="Saved as you wrote it, with no difference to accept. A Revision that waits when you save is dropped."
        />
        <Button type="submit" busy={saving.isPending && 'Saving…'}>
          Save
        </Button>
      </form>
    </Disclosure>
  )
}
