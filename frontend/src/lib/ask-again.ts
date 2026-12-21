import { useEffect, useEffectEvent } from 'react'

const EVERY = 3_000

/** Whether the user's hands are on the page, which nothing may then move under them. */
export function handsOn(): boolean {
  return (
    document.activeElement?.matches('input, textarea') === true ||
    document.querySelector('details[open][data-by-hand]') !== null
  )
}

/** While something is under way, look every three seconds how it stands, and take it over, but
 * never while the user is typing. One that fails is left at that: the next turn asks again. */
export function useAskAgain<Answer>(
  underWay: boolean,
  ask: () => Promise<Answer>,
  take: (answer: Answer) => void,
) {
  const turn = useEffectEvent(async () => {
    if (handsOn()) return
    try {
      const answer = await ask()
      // They may have begun to while it was asked for: the next turn will do.
      if (!handsOn()) take(answer)
    } catch {
      // The service is away or restarting.
    }
  })
  useEffect(() => {
    if (!underWay) return
    let asking = false
    const turns = setInterval(async () => {
      if (asking) return
      asking = true
      await turn()
      asking = false
    }, EVERY)
    return () => clearInterval(turns)
  }, [underWay])
}
