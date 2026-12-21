import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'

function citable(node: Node): Element | null {
  const element = node instanceof Element ? node : node.parentElement
  return element?.closest('[data-citable]') ?? null
}

/** Whether a selection that began in `within` goes on past it only to where the next text begins.
 * That is how a browser selects a whole paragraph on the third click. */
function endsWith(within: Element, range: Range): boolean {
  const past = document.createRange()
  past.selectNodeContents(within)
  past.collapse(false)
  if (past.comparePoint(range.endContainer, range.endOffset) <= 0) return false
  past.setEnd(range.endContainer, range.endOffset)
  return !past.toString().trim()
}

/** What is selected, when it lies within one passage of the Letter, the Posting or an answer. */
function selected(): { range: Range; text: string } | null {
  const selection = getSelection()
  if (!selection?.rangeCount || selection.isCollapsed) return null
  const range = selection.getRangeAt(0).cloneRange()
  const within = citable(range.startContainer)
  if (!within) return null
  if (within !== citable(range.endContainer)) {
    if (!endsWith(within, range)) return null
    range.setEnd(within, within.childNodes.length)
  }
  const text = selection.toString().trim()
  return text ? { range, text } : null
}

/** The button that comes up under a selected passage, and quotes it into the message about the
 * Letter, where what is typed goes below it. */
export function Cite({ onCite }: { onCite: (passage: string) => void }) {
  const [place, setPlace] = useState<{ top: number; left: number } | null>(null)
  useEffect(() => {
    // Once the selection the event makes is there.
    const offer = () =>
      setTimeout(() => {
        const box = selected()?.range.getBoundingClientRect()
        setPlace(
          box ? { top: box.bottom + scrollY + 6, left: Math.max(box.left + scrollX, 8) } : null,
        )
      })
    const withdraw = () => {
      if (!selected()) setPlace(null)
    }
    const ends = ['mouseup', 'keyup', 'touchend']
    for (const end of ends) document.addEventListener(end, offer)
    document.addEventListener('selectionchange', withdraw)
    return () => {
      for (const end of ends) document.removeEventListener(end, offer)
      document.removeEventListener('selectionchange', withdraw)
    }
  }, [])

  if (!place) return null
  return createPortal(
    <button
      type="button"
      style={place}
      // Pressed without taking the selection away.
      onMouseDown={(event) => event.preventDefault()}
      onClick={() => {
        const passage = selected()
        if (!passage) return
        getSelection()?.removeAllRanges()
        setPlace(null)
        onCite(passage.text)
      }}
      className="absolute z-20 min-h-9 rounded-control bg-ink px-3.5 font-label text-small font-semibold text-ground shadow-lift"
    >
      Cite
    </button>,
    document.body,
  )
}
