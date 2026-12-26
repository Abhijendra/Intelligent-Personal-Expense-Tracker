import { useEffect, useState } from 'react'
import { errorMessage, setTransactionCategory } from '../api/client'
import type { CategoryResult } from '../api/types'
import { useToast } from '../context/toast'
import { plural } from '../lib/format'

/** Category choices that are not saved yet: transaction id → chosen category. */
export type Drafts = ReadonlyMap<number, string>

export function useCategoryDrafts(applyCategory: (id: number, result: CategoryResult) => void) {
  const showToast = useToast()
  const [drafts, setDrafts] = useState<Drafts>(new Map())
  const [saving, setSaving] = useState(false)
  const hasDrafts = drafts.size > 0

  // The browser asks before closing or reloading the page with unsaved choices
  useEffect(() => {
    if (!hasDrafts) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [hasDrafts])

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

  return { drafts, saving, setDraft, discardDrafts, saveDrafts }
}
