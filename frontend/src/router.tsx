import type { QueryClient } from '@tanstack/react-query'
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  redirect,
} from '@tanstack/react-router'

import {
  fillInApplication,
  getApplicationQueryOptions,
  getApplicationsQueryOptions,
  getDocumentsQueryOptions,
  getProposalsQueryOptions,
  getSourceQueryOptions,
  getSourcesQueryOptions,
} from './api/generated'
import type { NotDone } from './api/request'
import { textBehind } from './lib/bookmark'
import { inFolder } from './lib/folder'
import { textIn } from './lib/search'
import { ApplicationPage } from './pages/application/page'
import { DashboardPage } from './pages/dashboard'
import { DeleteApplicationPage } from './pages/delete-application'
import { DocumentsPage } from './pages/documents'
import { LeftOutPage } from './pages/left-out'
import { NewApplicationPage } from './pages/new-application'
import { NotFoundPage } from './pages/not-found'
import { ProposalsPage } from './pages/proposals'
import { Shell } from './pages/shell'
import { SourcePage } from './pages/source'
import { SourcesPage } from './pages/sources'

interface Context {
  client: QueryClient
}

const root = createRootRouteWithContext<Context>()({
  component: Shell,
  notFoundComponent: NotFoundPage,
})

/** Asks for what a page shows on the way to it. Why it could not be had is for the page to say. */
const ahead = (asked: Promise<unknown>) => asked.catch(() => null).then(() => null)

const dashboard = createRoute({
  getParentRoute: () => root,
  path: '/',
  validateSearch: textIn('deleted', 'at'),
  loader: ({ context }) => ahead(context.client.ensureQueryData(getApplicationsQueryOptions())),
  component: DashboardPage,
})

// As the bookmark button and a phone's share sheet write them.
const handedIn = textIn('title', 'company', 'role', 'link', 'deadline', 'text')

/** The fields that hold something, so that they can be laid over others. */
function given(fields: Record<string, string | undefined>): Record<string, string> {
  return Object.fromEntries(
    Object.entries(fields).filter((field): field is [string, string] => field[1] !== undefined),
  )
}

const newApplication = createRoute({
  getParentRoute: () => root,
  path: '/applications/new',
  validateSearch: handedIn,
  loaderDeps: ({ search: { title, company, role, link, deadline, text } }) => ({
    title,
    fields: { company, role, link, deadline, text },
  }),
  // Filled in anew each time it is opened, and once: from then on the form is the user's.
  gcTime: 0,
  preload: false,
  staleTime: Number.POSITIVE_INFINITY,
  remountDeps: ({ search }) => search,
  loader: async ({ deps: { title, fields } }) => {
    const nothing = { company: '', role: '', link: '', deadline: '', text: '', holder: null }
    const filled = await fillInApplication({ title, ...fields }).then(
      (filledIn) => ({ filledIn, notFilledIn: null }),
      (notFilledIn: NotDone) => ({ filledIn: { ...nothing, ...given(fields) }, notFilledIn }),
    )
    // Too long to ask the service about, and nothing is guessed from it. Read off the browser,
    // since the router's own copy is decoded already.
    const selected = textBehind(window.location.hash)
    if (selected !== undefined) filled.filledIn.text = selected
    const { holder } = filled.filledIn
    if (holder) {
      throw redirect({
        to: '/applications/$company/$name',
        params: inFolder(holder.folder),
        search: { again: '1' },
        state: { text: selected ?? holder.text },
        replace: true,
      })
    }
    return filled
  },
  component: NewApplicationPage,
})

const application = createRoute({
  getParentRoute: () => root,
  path: '/applications/$company/$name',
  validateSearch: textIn('view', 'again'),
  loader: ({ context, params: { company, name } }) =>
    ahead(context.client.ensureQueryData(getApplicationQueryOptions(company, name))),
  component: ApplicationPage,
})

const deleteApplication = createRoute({
  getParentRoute: () => root,
  path: '/applications/$company/$name/delete',
  component: DeleteApplicationPage,
})

// Nothing is asked for on the way: the page itself tells the service that its list is shown.
const proposals = createRoute({
  getParentRoute: () => root,
  path: '/proposals',
  component: ProposalsPage,
})

const leftOut = createRoute({
  getParentRoute: () => root,
  path: '/proposals/left-out',
  loader: ({ context }) => ahead(context.client.ensureQueryData(getProposalsQueryOptions())),
  component: LeftOutPage,
})

const sources = createRoute({
  getParentRoute: () => root,
  path: '/sources',
  validateSearch: textIn('url', 'label', 'rule'),
  loader: ({ context }) => ahead(context.client.ensureQueryData(getSourcesQueryOptions())),
  component: SourcesPage,
})

const source = createRoute({
  getParentRoute: () => root,
  path: '/sources/$name',
  loader: ({ context, params: { name } }) =>
    ahead(context.client.ensureQueryData(getSourceQueryOptions(name))),
  component: SourcePage,
})

const documents = createRoute({
  getParentRoute: () => root,
  path: '/documents',
  loader: ({ context }) => ahead(context.client.ensureQueryData(getDocumentsQueryOptions())),
  component: DocumentsPage,
})

const routeTree = root.addChildren([
  dashboard,
  newApplication,
  application,
  deleteApplication,
  proposals,
  leftOut,
  sources,
  source,
  documents,
])

export function newRouter(client: QueryClient) {
  return createRouter({
    routeTree,
    context: { client },
    defaultPreload: 'intent',
    // What a page shows is kept by the query client, which knows how old it is.
    defaultPreloadStaleTime: 0,
    scrollRestoration: true,
    // Plain text both ways: an address the bookmark button or a phone's share sheet wrote says
    // what it says, also when that looks like a number.
    parseSearch: (search) => Object.fromEntries(new URLSearchParams(search)),
    stringifySearch: (search) => {
      const written = new URLSearchParams(
        Object.entries(search).filter(([, value]) => value !== undefined) as [string, string][],
      ).toString()
      return written && `?${written}`
    },
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof newRouter>
  }
  interface HistoryState {
    /** The text brought along to an Application whose Posting has none. */
    text?: string
    /** Why what led to the first page was written and not committed. */
    notCommitted?: string
  }
}
