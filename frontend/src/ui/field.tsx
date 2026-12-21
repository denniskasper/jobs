import { type ComponentProps, type ReactNode, useId } from 'react'

import { classes } from './classes'

const INPUT =
  'block w-full min-h-11 rounded-control border border-ink-3/60 bg-sheet px-3 py-2 text-body text-ink ' +
  'placeholder:text-ink-3 transition-[border-color,box-shadow] duration-150 focus:outline-none ' +
  'focus:border-accent focus:ring-3 focus:ring-accent/15 wide:min-h-9 wide:text-small'

interface About {
  label: ReactNode
  /** What there is to know about the field, under it. */
  note?: ReactNode
}

function Labelled({ id, label, note, children }: About & { id: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block font-label text-small text-ink-2">
        {label}
      </label>
      {children}
      {note && (
        <p id={`${id}-note`} className="max-w-[68ch] text-small text-ink-2">
          {note}
        </p>
      )}
    </div>
  )
}

export function Input({ label, note, id, className, ...rest }: About & ComponentProps<'input'>) {
  const own = useId()
  return (
    <Labelled id={id ?? own} label={label} note={note}>
      <input
        id={id ?? own}
        aria-describedby={note ? `${id ?? own}-note` : undefined}
        {...rest}
        className={classes(
          INPUT,
          'file:mr-3 file:rounded-[5px] file:border-0 file:bg-hair file:px-3 file:py-1 file:font-label file:font-semibold file:text-ink',
          className,
        )}
      />
    </Labelled>
  )
}

interface TextareaProps extends About, ComponentProps<'textarea'> {
  value: string
  /** At least so many lines are shown, and all there are. */
  lines: number
  code?: boolean
}

export function Textarea({ label, note, id, lines, code, className, ...rest }: TextareaProps) {
  const own = useId()
  return (
    <Labelled id={id ?? own} label={label} note={note}>
      <textarea
        id={id ?? own}
        rows={Math.max(rest.value.split('\n').length + 1, lines)}
        aria-describedby={note ? `${id ?? own}-note` : undefined}
        {...rest}
        className={classes(
          INPUT,
          'resize-y',
          // A file as it is on disk: more of a line has to fit than a finger needs.
          code && 'font-code !text-fine',
          className,
        )}
      />
    </Labelled>
  )
}

export function Select({ label, note, id, className, ...rest }: About & ComponentProps<'select'>) {
  const own = useId()
  return (
    <Labelled id={id ?? own} label={label} note={note}>
      <select id={id ?? own} {...rest} className={classes(INPUT, className)} />
    </Labelled>
  )
}

interface ChoiceProps {
  legend: string
  name: string
  choices: { value: string; label: string }[]
  chosen: string
  onChoose: (value: string) => void
  note?: ReactNode
}

/** One of a few, all of them in sight. */
export function Choice({ legend, name, choices, chosen, onChoose, note }: ChoiceProps) {
  return (
    <fieldset className="space-y-1.5">
      <legend className="font-label text-small text-ink-2">{legend}</legend>
      <div>
        {choices.map(({ value, label }) => (
          <label key={value} className="flex min-h-10 cursor-pointer items-center gap-2.5 wide:min-h-7">
            <input
              type="radio"
              name={name}
              value={value}
              checked={value === chosen}
              onChange={() => onChoose(value)}
              className="size-5 accent-accent wide:size-4"
            />
            {label}
          </label>
        ))}
      </div>
      {note && <p className="max-w-[68ch] text-small text-ink-2">{note}</p>}
    </fieldset>
  )
}
