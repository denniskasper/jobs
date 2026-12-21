import { useEffect, useState, useSyncExternalStore } from 'react'

import type { MessageAnswer } from '../../api/generated'

/** Whether it is a model's answer, which is what can be new to the user. */
export function isAnswer({ author, note }: MessageAnswer): boolean {
  return !note && author !== 'applicant'
}

function onVisibility(changed: () => void) {
  document.addEventListener('visibilitychange', changed)
  return () => document.removeEventListener('visibilitychange', changed)
}

/** Which answers came since this page was last seen, for as long as this visit lasts, and whether
 * one came while the page was out of sight. What was seen is kept by the browser, which is the one
 * place that knows; a first visit has nothing to compare with, so nothing on it is new. */
export function useNewAnswers(folder: string, messages: MessageAnswer[]) {
  const key = `seen:${folder}`
  const count = messages.filter(isAnswer).length
  const asked = messages.length > 0
  const visible = useSyncExternalStore(onVisibility, () => document.visibilityState === 'visible')
  const [since] = useState(() => {
    const kept = localStorage.getItem(key)
    return kept === null ? count : Number(kept)
  })
  const [seen, setSeen] = useState(since)
  useEffect(() => {
    // None at all may also be a Conversation that could not be read.
    if (!visible || !asked) return
    localStorage.setItem(key, String(count))
    setSeen(count)
  }, [key, visible, asked, count])
  return { since, unseen: !visible && count > seen }
}
