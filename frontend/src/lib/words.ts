/** The day of a moment, as the service wrote it. */
export function day(moment: string): string {
  return moment.slice(0, 10)
}

/** A moment to the minute, as the service wrote it. */
export function minute(moment: string): string {
  return moment.slice(0, 16).replace('T', ' ')
}

export function kilobytes(size: number): string {
  return `${(size / 1024).toFixed(1)} KB`
}

export function counted(count: number, one: string, several: string): string {
  return `${count} ${count === 1 ? one : several}`
}

export function capitalised(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
