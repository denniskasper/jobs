import { QueryClient, type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query'

import { NotDone } from '../api/request'

declare module '@tanstack/react-query' {
  interface Register {
    defaultError: NotDone
  }
}

export function newQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Long enough for a page to use what was fetched on the way to it, and no longer.
        staleTime: 2_000,
        refetchOnWindowFocus: false,
        // An answer that says no says no again. Only one that never came is asked for again.
        retry: (failures, error) => error.status === 0 && failures < 2,
      },
      // One that failed may have written all the same: asking again is for the user to do.
      mutations: { retry: false },
    },
  })
}

/** A change asked of the service. What it answers with is the page kept under `page`, as it stands
 * afterwards, and everything else that was read is out of date from then on. */
export function useChange<Answer, Asked = void>(
  change: (asked: Asked) => Promise<Answer>,
  { page, onDone }: { page?: QueryKey; onDone?: (answer: Answer) => void } = {},
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: (answer) => {
      if (page) client.setQueryData(page, answer)
      onDone?.(answer)
    },
    onSettled: (_answer, error) =>
      // One that was refused may be so because the page is out of date itself.
      void client.invalidateQueries({
        predicate: ({ queryKey }) => Boolean(error) || queryKey[0] !== page?.[0],
      }),
  })
}
