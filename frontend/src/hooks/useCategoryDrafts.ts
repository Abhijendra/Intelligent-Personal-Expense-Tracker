import { useState } from 'react'
import { errorMessage, setTransactionCategory } from '../api/client'
import type { CategoryResult } from '../api/types'
import { useToast } from '../context/toast'
import { plural } from '../lib/format'
import { useLeaveWarning } from './useLeaveWarning'

export const AUTO = '__auto__' // same value as AUTO in app/api/transactions.py

/** Category choices that are not saved yet: transaction id → chosen category. */
export type Drafts = ReadonlyMap<number, string>

export function useCategoryDrafts(applyCategory: (id: number, result: CategoryResult) => void) {
  const showToast = useToast()
  const [drafts, setDrafts] = useState<Drafts>(new Map())
  const [saving, setSaving] = useState(false)
  useLeaveWarning(drafts.size > 0)

  /** Remembers a choice, or forgets it when `choice` is null. */
  function setDraft(id: number, choice: string | null) {
    setDrafts((current) => {
      const next = new Map(current)
      if (choice === null) next.delete(id)
      else next.set(id, choice)
      return next
    })
  }

  const discardDrafts = () => setDrafts(new Map())

  /** Forgets choices whose category no longer exists. */
  function keepDraftsFor(names: string[]) {
    const valid = new Set([...names, AUTO, 'Miscellaneous'])
    setDrafts((current) => new Map([...current].filter(([, choice]) => valid.has(choice))))
  }

  /** Saves every choice. Any that fail stay as drafts, so they can be tried again. */
  async function saveDrafts() {
    setSaving(true)
    const entries = [...drafts]
    const results = await Promise.allSettled(entries.map(([id, choice]) => setTransactionCategory(id, choice)))

    const failed = new Map<number, string>()
    let reason = ''
    results.forEach((result, i) => {
      const [id, choice] = entries[i]
      if (result.status === 'fulfilled') {
        applyCategory(id, result.value)
      } else {
        failed.set(id, choice)
        reason = errorMessage(result.reason)
      }
    })
    setDrafts(failed)
    setSaving(false)

    const saved = entries.length - failed.size
    if (saved > 0) showToast(`${plural(saved, 'change')} saved.`, 'success')
    if (failed.size > 0) showToast(`${plural(failed.size, 'change')} not saved. ${reason}`, 'error')
  }

  return { drafts, saving, setDraft, discardDrafts, keepDraftsFor, saveDrafts }
}
