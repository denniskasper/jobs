/** A message about the Letter while it is written: passages, each with what is said about it, after
 * what is said about none. It is sent and kept as Markdown, in which a passage is a quote. */
export interface Draft {
  /** What comes before the first passage. None when the message began with one. */
  opening: string | null
  passages: Passage[]
}

export interface Passage {
  passage: string
  said: string
}

export const NOTHING_SAID: Draft = { opening: '', passages: [] }

/** The message with a passage below what it holds already, and nothing said about it yet. */
export function cite({ opening, passages }: Draft, passage: string): Draft {
  return {
    opening: opening?.trim() ? opening : null,
    passages: [...passages, { passage: tidy(passage), said: '' }],
  }
}

/** The message without one of its passages. What was said about it stays, with what is above. */
export function uncite({ opening, passages }: Draft, place: number): Draft {
  const said = passages[place]?.said ?? ''
  const above = passages[place - 1]
  const left = passages.filter((_, each) => each !== place)
  if (above) {
    left[place - 1] = { ...above, said: joined(above.said, said) }
    return { opening, passages: left }
  }
  const before = joined(opening ?? '', said)
  return { opening: before || left.length === 0 ? before : null, passages: left }
}

/** The message as it is sent. */
export function written({ opening, passages }: Draft): string {
  return passages.reduce(
    (text, { passage, said }) => joined(joined(text, quoted(passage)), said),
    (opening ?? '').trim(),
  )
}

/** A message that was sent, as what it quotes and what it says, in their order. */
export function parts(message: string): { quote: boolean; text: string }[] {
  const found: { quote: boolean; lines: string[] }[] = []
  for (const line of message.split(/\r?\n/)) {
    const quote = line.startsWith('>')
    const last = found.at(-1)
    const text = quote ? line.replace(/^> ?/, '') : line
    if (last?.quote === quote) last.lines.push(text)
    else found.push({ quote, lines: [text] })
  }
  return found
    .map(({ quote, lines }) => ({ quote, text: lines.join('\n').replace(/^\n+|\s+$/g, '') }))
    .filter(({ text }) => text)
}

const joined = (above: string, below: string) =>
  [above.trim(), below.trim()].filter(Boolean).join('\n\n')

const tidy = (passage: string) =>
  passage
    .trim()
    .split(/\r?\n/)
    .map((line) => line.trim())
    .join('\n')

const quoted = (passage: string) =>
  passage
    .split('\n')
    .map((line) => (line ? `> ${line}` : '>'))
    .join('\n')
