import { QueryClient, type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query'

import { NotDone } from '../api/request'
import { useReport } from '../ui/refusal'

declare module '@tanstack/react-query' {
  interface Register {
    defaultError: NotDone
  }
}

export function newQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Asked also when the browser takes itself for offline: the service may be on this machine,
        // and one that does not answer is to be said rather than waited for.
        networkMode: 'always',
        // Long enough for a page to use what was fetched on the way to it, and no longer.
        staleTime: 2_000,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        // An answer that says no says no again. Only one that never came is asked for again.
        retry: (failures, error) => error.status === 0 && failures < 2,
      },
      // One that failed may have written all the same: asking again is for the user to do.
      mutations: { networkMode: 'always', retry: false },
    },
  })
}

interface Options<Answer> {
  /** Where the page the change answers with is kept. */
  page?: QueryKey
  /** What to call it when it is refused. */
  what?: string
  onDone?: (answer: Answer) => void
  /** Takes over what is said when it was refused. */
  onRefused?: (why: NotDone) => void
}

/** A change asked of the service. What it answers with is the page kept under `page`, as it stands
 * afterwards, and everything else that was read is out of date from then on. Why it was refused is
 * said by the place on the page it was asked in. */
export function useChange<Answer, Asked = void>(
  change: (asked: Asked) => Promise<Answer>,
  { page, what = 'Not done.', onDone, onRefused }: Options<Answer> = {},
) {
  const client = useQueryClient()
  const report = useReport()
  return useMutation({
    mutationFn: change,
    onMutate: () => report(null),
    onSuccess: (answer) => {
      if (page) client.setQueryData(page, answer)
      onDone?.(answer)
    },
    onError: (error) => (onRefused ? onRefused(error) : report({ what, why: error.message })),
    onSettled: (_answer, error) =>
      // One that was refused may be so because the page is out of date itself.
      void client.invalidateQueries({
        predicate: ({ queryKey }) => Boolean(error) || queryKey[0] !== page?.[0],
      }),
  })
}
