import { useOutletContext } from 'react-router'
import type { Dashboard } from '../api/types'
import type { useCategoryDrafts } from '../hooks/useCategoryDrafts'

export interface Shell {
  data: Dashboard
  reload: () => void
  categoryDrafts: ReturnType<typeof useCategoryDrafts>
}

/** The loaded data, for any page shown inside AppShell. */
export const useShell = () => useOutletContext<Shell>()
