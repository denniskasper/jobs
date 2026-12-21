import { useEffect } from 'react'

const ICON = '/static/favicon.svg'
const MARKED_ICON = '/static/favicon-new.svg'

/** Names the browser's tab, with a mark on it and on its icon while there is news. */
export function usePageTitle(title: string, marked: boolean) {
  useEffect(() => {
    document.title = marked ? `● ${title}` : title
    const icon = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
    if (icon) icon.href = marked ? MARKED_ICON : ICON
    return () => {
      if (icon) icon.href = ICON
    }
  }, [title, marked])
}
