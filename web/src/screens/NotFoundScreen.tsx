import { ButtonLink, EmptyState } from 'strata-react'

export function NotFoundScreen() {
  return (
    <EmptyState title="There is no such page" action={<ButtonLink to="/">All years</ButtonLink>}>
      The address does not match anything here.
    </EmptyState>
  )
}
