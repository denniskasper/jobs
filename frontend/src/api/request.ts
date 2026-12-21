/** What the service would not or could not do, in its own words. */
export class NotDone extends Error {
  constructor(
    message: string,
    /** The answer's status, 0 when there was no answer. */
    readonly status: number,
    /** Whether it was carried out all the same, and only not committed. */
    readonly written = false,
  ) {
    super(message)
    this.name = 'NotDone'
  }
}

/** What the generated client says a failed exchange throws. */
export type ErrorType<_Declared> = NotDone

/** One exchange with the service. Throws NotDone for anything but success. */
export async function request<T>(url: string, options?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, options)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new NotDone('The service did not answer. Check the connection and try again.', 0)
  }
  if (response.status === 204) return undefined as T
  const answered: unknown = await response.json().catch(() => null)
  if (!response.ok) throw notDone(answered, response.status)
  return answered as T
}

function notDone(answered: unknown, status: number): NotDone {
  if (answered !== null && typeof answered === 'object' && 'detail' in answered) {
    // An error the service has words for is that of a change it wrote and could not commit.
    return new NotDone(String(answered.detail), status, status === 500)
  }
  return new NotDone(`The service answered with an error (${status}).`, status)
}
