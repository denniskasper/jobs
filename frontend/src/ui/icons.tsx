import type { ReactNode } from 'react'

import { classes } from './classes'

function Drawn({ children, small }: { children: ReactNode; small?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className={classes(
        'flex-none fill-none stroke-current',
        small ? 'size-4 stroke-2' : 'size-[22px] stroke-[1.6]',
      )}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {children}
    </svg>
  )
}

/** An envelope: what went out. */
export const ApplicationsIcon = () => (
  <Drawn>
    <rect x="3" y="5.5" width="18" height="13" rx="1.5" />
    <path d="m3.5 6.5 8.5 6.5 8.5-6.5" />
  </Drawn>
)

/** An in-tray: what waits for a decision. */
export const ProposalsIcon = () => (
  <Drawn>
    <path d="M3 13.5 5.5 5h13L21 13.5V19H3z" />
    <path d="M3 13.5h5.5a3.5 3.5 0 0 0 7 0H21" />
  </Drawn>
)

/** A signpost: where Postings are found. */
export const SourcesIcon = () => (
  <Drawn>
    <path d="M12 3v18M9 21h6" />
    <path d="M6 5h11l2.5 2.5L17 10H6zM18 12.5H8L5.5 15 8 17.5" />
  </Drawn>
)

/** A paperclip: what goes along. */
export const DocumentsIcon = () => (
  <Drawn>
    <path d="m19.5 11.5-7.8 7.8a4.6 4.6 0 0 1-6.5-6.5l8.4-8.4a3 3 0 0 1 4.3 4.3l-8.3 8.3a1.5 1.5 0 0 1-2.1-2.1l7.1-7.1" />
  </Drawn>
)

/** Quotation marks: a passage from elsewhere, on a line of text. */
export const QuoteIcon = () => (
  <span className="mt-[3px]">
    <Drawn small>
      <path d="M10 7H4v6h6zM10 13c0 3-1.5 4.5-4 5M20 7h-6v6h6zM20 13c0 3-1.5 4.5-4 5" />
    </Drawn>
  </span>
)

/** A cross: takes away what it stands beside. */
export const CloseIcon = () => (
  <Drawn small>
    <path d="m6 6 12 12M18 6 6 18" />
  </Drawn>
)
