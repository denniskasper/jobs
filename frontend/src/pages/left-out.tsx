import { Link } from '@tanstack/react-router'

import { useProposals } from '../api/generated'
import { Badge } from '../ui/badge'
import { ButtonLink } from '../ui/button'
import { Note } from '../ui/note'
import { Page } from '../ui/page'
import { Loaded } from './loaded'
import { Outward, ProposalProblems } from './proposals'

export function LeftOutPage() {
  const asked = useProposals()
  return (
    <Loaded asked={asked} heading="Not proposed">
      {(listing) => (
        <Page
          name="Not proposed"
          heading="Not proposed"
          actions={
            <ButtonLink look="quiet" to="/proposals">
              Back to the proposals
            </ButtonLink>
          }
        >
          <ProposalProblems listing={listing} />
          {listing.left_out.length === 0 ? (
            <Note>Every kept Posting is proposed or waiting to be.</Note>
          ) : (
            <ul id="left-out" className="border-t border-hair">
              {listing.left_out.map((each) => (
                <li
                  key={`${each.source}/${each.name}`}
                  className="grid gap-x-8 gap-y-1.5 border-b border-hair py-3.5 wide:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
                >
                  <div className="wrap-anywhere">
                    <p className="font-label text-name font-semibold">{each.company}</p>
                    <p>
                      <Outward to={each.url}>{each.role}</Outward>
                    </p>
                    <p className="text-small text-ink-3">
                      {each.location && `${each.location}, from `}
                      <Link to="/sources/$name" params={{ name: each.source }}>
                        {each.source}
                      </Link>
                    </p>
                  </div>
                  <div>
                    <Badge tone="past">{each.why}</Badge>
                    <Note>{each.reason}.</Note>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Page>
      )}
    </Loaded>
  )
}
