import { useOutletContext } from 'react-router'
import type { Dashboard } from '../api/types'
import type { useCategoryDrafts } from '../hooks/useCategoryDrafts'
import type { CategoryEditor } from '../hooks/useCategoryEditor'

export interface Shell {
  data: Dashboard
  reload: () => void
  categoryDrafts: ReturnType<typeof useCategoryDrafts>
  categoryEditor: CategoryEditor
}

/** The loaded data, for any page shown inside AppShell. */
export const useShell = () => useOutletContext<Shell>()
