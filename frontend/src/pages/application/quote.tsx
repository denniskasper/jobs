import { classes } from '../../ui/classes'
import { CloseIcon, QuoteIcon } from '../../ui/icons'

/** A passage that is quoted in a message, its first lines when it is long. */
export function Quote({ passage, onRemove }: { passage: string; onRemove?: () => void }) {
  return (
    <div
      className={classes(
        'flex items-start gap-2 rounded-control bg-accent/10 py-1.5 pl-2.5 text-small text-accent',
        !onRemove && 'pr-2.5',
      )}
    >
      <QuoteIcon />
      <blockquote
        title={passage}
        className="line-clamp-3 min-w-0 flex-1 whitespace-pre-line wrap-anywhere"
      >
        {passage}
      </blockquote>
      {onRemove && (
        <button
          type="button"
          aria-label="Remove this passage"
          onClick={onRemove}
          className="-my-1.5 flex size-9 flex-none items-center justify-center rounded-control opacity-70 hover:opacity-100"
        >
          <CloseIcon />
        </button>
      )}
    </div>
  )
}
