import { getRouteApi } from '@tanstack/react-router'

import { type ApplicationPage, getApplicationQueryKey } from '../../api/generated'
import { useChange } from '../../lib/query'
import type { At } from './page'

const route = getRouteApi('/applications/$company/$name')

interface Options {
  what?: string
  onDone?: () => void
}

/** A change to the Application, which is answered with its page. */
export function useApplicationChange<Asked = void>(
  at: At,
  change: (asked: Asked) => Promise<ApplicationPage>,
  { what, onDone }: Options = {},
) {
  const { again } = route.useSearch()
  const navigate = route.useNavigate()
  return useChange(change, {
    page: getApplicationQueryKey(at.company, at.name),
    what,
    onDone: () => {
      onDone?.()
      // That its link was brought in again is said until something is done here.
      if (again !== undefined) {
        void navigate({
          search: (search) => ({ ...search, again: undefined }),
          replace: true,
          resetScroll: false,
        })
      }
    },
  })
}
