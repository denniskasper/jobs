import { ButtonLink } from '../ui/button'
import { Note } from '../ui/note'
import { Page } from '../ui/page'

export function NotFoundPage() {
  return (
    <Page name="No such page" heading="No such page">
      <Note>Nothing is at this address.</Note>
      <ButtonLink look="quiet" to="/">
        To the Applications
      </ButtonLink>
    </Page>
  )
}
