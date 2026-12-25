import { useOutletContext } from 'react-router'
import type { CategoryResult, Dashboard } from '../api/types'

export interface Shell {
  data: Dashboard
  reload: () => void
  applyCategory: (id: number, result: CategoryResult) => void
}

/** The loaded data, for any page shown inside AppShell. */
export const useShell = () => useOutletContext<Shell>()
