import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'

import {
  type ProposalAnswer,
  type ProposalsPage as Listing,
  dismiss,
  getShellQueryKey,
  proposals as lookAtProposals,
  pursue,
  showProposals,
} from '../api/generated'
import type { NotDone } from '../api/request'
import { useChange } from '../lib/query'
import { minute } from '../lib/words'
import { Button, ButtonLink } from '../ui/button'
import { Facts } from '../ui/facts'
import { Note, Refused, Unreadables } from '../ui/note'
import { Page } from '../ui/page'
import { Loaded } from './loaded'

/** The list as it was shown, which is another thing than the list looked at. */
export const SHOWN = ['proposals shown'] as const

interface Shown {
  listing: Listing
  /** What was shown for the first time could not be committed. */
  refused: NotDone | null
}

export function ProposalsPage() {
  const client = useQueryClient()
  const asked = useQuery({
    queryKey: SHOWN,
    // Showing is what starts the clock on a Posting, so it is asked for by this page alone, and
    // never on the way to it.
    queryFn: async (): Promise<Shown> => {
      try {
        const listing = await showProposals()
        return { listing, refused: null }
      } catch (error) {
        return { listing: await lookAtProposals(), refused: error as NotDone }
      } finally {
        void client.invalidateQueries({ queryKey: getShellQueryKey() })
      }
    },
  })
  return (
    <Loaded asked={asked} heading="Proposals">
      {({ listing, refused }) => <ProposalList listing={listing} notShown={refused} />}
    </Loaded>
  )
}

function ProposalList({ listing, notShown }: { listing: Listing; notShown: NotDone | null }) {
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set())
  const client = useQueryClient()
  const take = (after: Listing) =>
    client.setQueryData<Shown>(SHOWN, { listing: after, refused: null })
  const pursuing = useChange(pursue, { onDone: take })
  const dismissing = useChange(
    ({ source, name }: ProposalAnswer) => dismiss(source, name),
    { onDone: take },
  )
  // Of what was ticked, what is still there to be pursued.
  const chosen = listing.proposals.map(keyOf).filter((each) => ticked.has(each))

  function tick(proposal: string, on: boolean) {
    const after = new Set(ticked)
    if (on) after.add(proposal)
    else after.delete(proposal)
    setTicked(after)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    dismissing.reset()
    pursuing.mutate({ postings: chosen })
  }

  return (
    <Page
      name="Proposals"
      heading="Proposals"
      actions={
        <ButtonLink look="quiet" to="/proposals/left-out">
          Not proposed: {listing.left_out.length}
        </ButtonLink>
      }
    >
      <Refused why={pursuing.error ?? dismissing.error ?? notShown} />
      <ProposalProblems listing={listing} />
      {listing.proposals.length === 0 ? (
        <Note>Nothing is proposed.</Note>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <ul id="proposals" className="border-t border-hair">
            {listing.proposals.map((proposal) => (
              <Proposal
                key={keyOf(proposal)}
                proposal={proposal}
                ticked={ticked.has(keyOf(proposal))}
                onTick={(on) => tick(keyOf(proposal), on)}
                dismissing={dismissing.isPending && dismissing.variables === proposal}
                onDismiss={() => {
                  pursuing.reset()
                  dismissing.mutate(proposal)
                }}
              />
            ))}
          </ul>
          {/* What is ticked is pursued from wherever the list has been read to. */}
          <div className="sticky bottom-[calc(72px+env(safe-area-inset-bottom,0px))] z-10 wide:bottom-4">
            <Button
              type="submit"
              busy={pursuing.isPending && 'Pursuing…'}
              className="w-full shadow-lift wide:w-auto"
            >
              Pursue what is ticked{chosen.length > 0 && `: ${chosen.length}`}
            </Button>
          </div>
        </form>
      )}
      {listing.held_back > 0 && (
        <Note>
          {listing.held_back} more {listing.held_back === 1 ? 'is' : 'are'} held back by the cap of{' '}
          {listing.cap} a day. They have not been shown, so nothing ages out on them, and they come
          before anything found later.
        </Note>
      )}
    </Page>
  )
}

function keyOf({ source, name }: ProposalAnswer): string {
  return `${source}/${name}`
}

interface ProposalProps {
  proposal: ProposalAnswer
  ticked: boolean
  onTick: (on: boolean) => void
  dismissing: boolean
  onDismiss: () => void
}

function Proposal({ proposal, ticked, onTick, dismissing, onDismiss }: ProposalProps) {
  const { company, role, url } = proposal
  return (
    <li className="grid grid-cols-[2.75rem_minmax(0,1fr)] gap-y-3 border-b border-hair py-4 wide:grid-cols-[2.25rem_minmax(0,1fr)_17rem_auto] wide:gap-x-6">
      <label className="-m-2 flex size-11 items-start justify-start self-start p-2 wide:pt-2.5">
        <input
          type="checkbox"
          checked={ticked}
          onChange={(event) => onTick(event.target.checked)}
          aria-label={`Pursue ${company}, ${role}`}
          className="size-[22px] accent-accent wide:size-[18px]"
        />
      </label>
      <div className="space-y-1.5">
        <p className="font-label text-name font-semibold wrap-anywhere">{company}</p>
        <p className="wrap-anywhere">
          <Outward to={url}>{role}</Outward>
        </p>
        <Description proposal={proposal} />
        <Note>
          <strong className="text-ink">Proposed because</strong> {proposal.reason}.
        </Note>
      </div>
      <div className="col-start-2 wide:col-start-3">
        <Facts
          facts={[
            ['Location', proposal.location],
            ['Deadline', proposal.deadline],
            ['Pay', proposal.pay],
            ['Reference', proposal.identifier],
            ['Posted', proposal.posted],
            [
              'Source',
              <Link key="source" to="/sources/$name" params={{ name: proposal.source }}>
                {proposal.source}
              </Link>,
            ],
            ['Found', proposal.first_seen && minute(proposal.first_seen)],
            ['Ages out', proposal.ages_out],
          ]}
        />
      </div>
      <div className="col-start-2 justify-self-end wide:col-start-4">
        <Button
          look="small"
          aria-label={`Dismiss ${company}, ${role}`}
          busy={dismissing && 'Dismissing…'}
          onClick={onDismiss}
        >
          Dismiss
        </Button>
      </div>
    </li>
  )
}

function Description({ proposal: { extract, description } }: { proposal: ProposalAnswer }) {
  if (!description) return null
  if (!extract) return <Note className="whitespace-pre-line">{description}</Note>
  return (
    <details className="group max-w-[68ch] text-small wrap-anywhere text-ink-2">
      <summary className="no-marker">
        <span className="group-open:hidden">
          {extract} <span className="text-accent underline underline-offset-2">Read on</span>
        </span>
        <span className="hidden text-ink-3 group-open:inline">The whole description</span>
      </summary>
      <div className="mt-1.5 whitespace-pre-line">{description}</div>
    </details>
  )
}

/** A link out of the app, to a page that is told nothing of where it was followed from. */
export function Outward({ to, children }: { to: string | null; children: string }) {
  if (!to) return children
  return (
    <a href={to} target="_blank" rel="noreferrer">
      {children}
    </a>
  )
}

export function ProposalProblems({ listing }: { listing: Listing }) {
  return (
    <Unreadables
      files={listing.problems}
      one="file"
      several="files"
      remedy="Fix the file by hand and reload. Until then nothing in it is proposed."
    />
  )
}
