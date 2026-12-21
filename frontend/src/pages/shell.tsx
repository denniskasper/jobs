import { useQueryClient } from '@tanstack/react-query'
import { Link, Outlet, useLocation } from '@tanstack/react-router'
import { type ReactNode, useEffect } from 'react'

import { getShellQueryKey, useShell } from '../api/generated'
import { Mark } from '../ui/badge'
import { classes } from '../ui/classes'
import { ApplicationsIcon, DocumentsIcon, ProposalsIcon, SourcesIcon } from '../ui/icons'
import { Alert } from '../ui/note'

/** What is around every page: the pages themselves, along the bottom edge of a phone, where a
 * thumb is, and along the top of a wider screen; and what is to be known wherever one is. */
export function Shell() {
  const { data: shell } = useShell()
  const at = useLocation({ select: ({ pathname }) => pathname })
  const client = useQueryClient()
  // What is around the pages is as fresh as each of them: polls and pushes go on by themselves.
  useEffect(() => {
    void client.invalidateQueries({ queryKey: getShellQueryKey() })
  }, [client, at])
  return (
    <div className="group isolate flex min-h-dvh flex-col">
      {shell?.development && (
        <div
          role="note"
          className="sticky top-0 z-30 bg-todo px-4 py-1.5 text-center font-label text-small font-semibold text-[#1A2238]"
        >
          Development server. Not the real job search.
        </div>
      )}
      <div className="mx-auto w-full max-w-[1240px] flex-1 px-4 pb-10 group-has-data-wide:max-w-[1560px] wide:px-10">
        <header className="flex items-center justify-between gap-8 pt-4 pb-6 wide:mb-12 wide:border-b wide:border-hair wide:pt-0 wide:pb-0">
          <span className="font-label font-semibold">Job search</span>
          <nav
            aria-label="Pages"
            className="pb-safe fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-hair bg-sheet px-1 wide:static wide:mr-auto wide:flex wide:gap-7 wide:border-0 wide:bg-transparent wide:p-0"
          >
            <Tab to="/" icon={<ApplicationsIcon />}>
              Applications
            </Tab>
            <Tab
              to="/proposals"
              icon={<ProposalsIcon />}
              marker={
                shell && shell.proposals_new > 0 ? (
                  <Marker
                    tone="attention"
                    count={shell.proposals_new}
                    words={`${shell.proposals_new} new ${shell.proposals_new === 1 ? 'Proposal' : 'Proposals'}`}
                  />
                ) : null
              }
            >
              Proposals
            </Tab>
            <Tab
              to="/sources"
              icon={<SourcesIcon />}
              marker={
                shell?.sources_marker ? (
                  <Marker
                    // The neutral dot also for one that ended in a Source: only what is left to
                    // read is an alert.
                    tone={shell.sources_marker.to_be_read ? 'attention' : 'past'}
                    words={
                      shell.sources_marker.to_be_read
                        ? 'A Registration has ended with something to read'
                        : 'A Registration is waiting or under way, or has ended in a Source'
                    }
                  />
                ) : null
              }
            >
              Sources
            </Tab>
            <Tab to="/documents" icon={<DocumentsIcon />}>
              Documents
            </Tab>
          </nav>
          <span className="figures text-small text-ink-3">{shell?.today}</span>
        </header>
        {shell?.not_pushed && (
          <Alert className="mb-6">
            <strong>Not pushed.</strong> There are changes committed on this server that the data
            repository does not have: {shell.not_pushed}
          </Alert>
        )}
        <Outlet />
      </div>
      <footer className="mx-auto w-full max-w-[1240px] px-4 group-has-data-wide:max-w-[1560px] pb-[calc(76px+env(safe-area-inset-bottom,0px))] text-right wide:px-10 wide:pb-8">
        <span className="figures text-small text-ink-3">{shell && `v${shell.version}`}</span>
      </footer>
    </div>
  )
}

interface TabProps {
  to: '/' | '/proposals' | '/sources' | '/documents'
  icon: ReactNode
  marker?: ReactNode
  children: string
}

function Tab({ to, icon, marker, children }: TabProps) {
  const at = useLocation({ select: ({ pathname }) => pathname })
  // The pages of one Application belong to the list of them.
  const on = to === '/' ? at === '/' || at.startsWith('/applications') : at.startsWith(to)
  return (
    <Link
      to={to}
      aria-current={on ? 'page' : undefined}
      className={classes(
        'relative flex min-h-[60px] flex-col items-center justify-center gap-0.5 font-label text-fine transition-colors duration-150 hover:text-ink wide:min-h-16 wide:flex-row wide:text-body',
        on ? 'font-semibold text-ink' : 'font-medium text-ink-3',
      )}
    >
      <span className="wide:hidden">{icon}</span>
      <span className="flex items-center gap-1.5 whitespace-nowrap">
        {children}
        {marker}
      </span>
      {on && (
        <span
          aria-hidden="true"
          className="absolute inset-x-4 -top-px h-[3px] bg-ink wide:inset-x-0 wide:top-auto wide:-bottom-px"
        />
      )}
    </Link>
  )
}

function Marker({ tone, count, words }: { tone: 'attention' | 'past'; count?: number; words: string }) {
  return (
    <span className="inline-flex items-center gap-1 font-semibold text-ink-2">
      <Mark tone={tone} className="size-2" />
      {count !== undefined && (
        <span aria-hidden="true" className="figures">
          {count}
        </span>
      )}
      <span className="sr-only">{words}</span>
    </span>
  )
}
