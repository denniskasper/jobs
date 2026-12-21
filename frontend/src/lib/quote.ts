/** A passage as it is cited in a message, below what the message holds already and with room to
 * type under it. */
export function cited(message: string, passage: string): string {
  const quote = passage
    .trim()
    .split(/\r?\n/)
    .map((line) => (line.trim() ? `> ${line.trim()}` : '>'))
    .join('\n')
  const gap = !message || message.endsWith('\n\n') ? '' : message.endsWith('\n') ? '\n' : '\n\n'
  return `${message}${gap}${quote}\n\n`
}
