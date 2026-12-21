import { Link, getRouteApi, useLocation } from '@tanstack/react-router'

import {
  type ApplicationRow,
  type Dashboard,
  Status,
  type Status as StatusOf,
  getApplicationsQueryKey,
  setStatus,
  useApplications,
} from '../api/generated'
import { inFolder } from '../lib/folder'
import { useChange } from '../lib/query'
import { Mark, STATUS } from '../ui/badge'
import { ButtonLink } from '../ui/button'
import { classes } from '../ui/classes'
import { Note, Status as Said, Unreadables } from '../ui/note'
import { Page } from '../ui/page'
import { Refused, Refusing } from '../ui/refusal'
import { Loaded } from './loaded'
import { Timeline } from './timeline'

const route = getRouteApi('/')

export function DashboardPage() {
  const asked = useApplications()
  // One that was created or deleted and not committed leads here, where what became of it is seen.
  const notCommitted = useLocation({ select: ({ state }) => state.notCommitted })
  return (
    <Loaded asked={asked} heading="Applications">
      {(dashboard) => (
        <Refusing initial={notCommitted ? { what: 'Not done.', why: notCommitted } : null}>
          <Applications dashboard={dashboard} />
        </Refusing>
      )}
    </Loaded>
  )
}

function Applications({ dashboard }: { dashboard: Dashboard }) {
  const { applications, problems, timeline } = dashboard
  const { deleted, at } = route.useSearch()
  const navigate = route.useNavigate()
  const change = useChange(
    ({ folder, status }: { folder: string; status: StatusOf }) => {
      const { company, name } = inFolder(folder)
      return setStatus(company, name, { status })
    },
    {
      page: getApplicationsQueryKey(),
      onDone: () => {
        // What was said of a Deletion is said once.
        if (deleted) void navigate({ search: {}, replace: true, resetScroll: false })
      },
    },
  )
  return (
    <Page
      heading={applications.length > 0 ? timeline.headline : 'Applications'}
      actions={<ButtonLink to="/applications/new">New Application</ButtonLink>}
    >
      <Refused />
      {deleted && (
        <Said>
          Deleted {deleted}
          {at && ` at ${at}`}.
        </Said>
      )}
      <Unreadables
        files={problems}
        one="Application record"
        several="Application records"
        remedy="Fix the file by hand and reload."
      />
      {applications.length === 0 ? (
        <Note>No Applications yet.</Note>
      ) : (
        <>
          <p className="max-w-[62ch] text-letter text-ink-2">{timeline.summary}</p>
          <Timeline timeline={timeline} applications={applications} />
          <ul id="applications" className="border-t border-hair">
            {applications.map((application) => (
              <Row
                key={application.folder}
                application={application}
                changing={change.isPending && change.variables.folder === application.folder}
                onChange={(status) => change.mutate({ folder: application.folder, status })}
              />
            ))}
          </ul>
        </>
      )}
    </Page>
  )
}

interface RowProps {
  application: ApplicationRow
  changing: boolean
  onChange: (status: StatusOf) => void
}

function Row({ application, changing, onChange }: RowProps) {
  const { company, role, date, folder } = application
  return (
    <li className="relative grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 border-b border-hair py-3.5 hover:bg-hair-soft wide:grid-cols-[minmax(0,2fr)_minmax(0,4fr)_7rem_9.5rem] wide:py-2.5">
      <Link
        to="/applications/$company/$name"
        params={inFolder(folder)}
        // The whole line leads there, but for the box that changes the Status.
        className="font-label text-name font-semibold wrap-anywhere decoration-accent decoration-[1.5px] underline-offset-4 before:absolute before:inset-0 hover:underline"
      >
        {company}
      </Link>
      <span className="col-span-2 text-small wrap-anywhere text-ink-2 wide:col-span-1">{role}</span>
      <span className="figures text-small text-ink-3">{date}</span>
      <StatusBox
        label={`Change the Status of ${company}, ${role}`}
        status={application.status}
        busy={changing}
        onChange={onChange}
      />
    </li>
  )
}

interface StatusBoxProps {
  label: string
  status: StatusOf
  busy: boolean
  onChange: (status: StatusOf) => void
}

/** The Status as it stands, which is also the box that changes it. */
function StatusBox({ label, status, busy, onChange }: StatusBoxProps) {
  return (
    <span
      className={classes(
        'relative col-start-2 row-start-1 flex items-center justify-self-end wide:col-start-4 wide:justify-self-stretch',
        busy && 'opacity-60',
      )}
    >
      <Mark tone={STATUS[status].tone} className="pointer-events-none absolute left-3" />
      <select
        aria-label={label}
        aria-busy={busy || undefined}
        disabled={busy}
        value={status}
        onChange={(event) => onChange(event.target.value as StatusOf)}
        className="min-h-10 w-full appearance-none rounded-full border border-hair bg-sheet py-1 pr-8 pl-7.5 font-label text-body font-medium text-ink hover:border-ink-3 wide:min-h-8 wide:text-small"
      >
        {Object.values(Status).map((each) => (
          <option key={each} value={each}>
            {STATUS[each].label}
          </option>
        ))}
      </select>
      <svg
        viewBox="0 0 10 6"
        aria-hidden="true"
        className="pointer-events-none absolute right-3 w-2.5 fill-none stroke-ink-3 stroke-[1.6]"
      >
        <path d="m1 1 4 4 4-4" />
      </svg>
    </span>
  )
}
