import { useCallback, useState } from 'react'
import { errorMessage, getCategories, saveCategories } from '../api/client'
import type { CategoriesUpdate, Category, CategoryType } from '../api/types'
import { useToast } from '../context/toast'
import { categoryLabel, sortedMessage } from '../lib/format'
import { useLeaveWarning } from './useLeaveWarning'

/** A category as edited on the page. */
export interface EditedCategory {
  key: string // stays the same while the name changes
  id: number | null // null: not saved yet
  savedName: string // '' when not saved yet
  name: string // as typed
  keywords: string[]
  type: CategoryType
}

interface Edits {
  items: EditedCategory[]
  // Deleted category id → key of the category its transactions move to (null: none)
  moves: Map<number, string | null>
}

const startEdits = (saved: Category[]): Edits => ({
  items: saved.map((c) => ({
    key: String(c.id),
    id: c.id,
    savedName: c.name,
    name: categoryLabel(c.name),
    keywords: c.keywords,
    type: c.type,
  })),
  moves: new Map(),
})

/** "personal-care" is shown as "Personal care": keep the saved name unless it was really changed. */
const nameToSave = (c: EditedCategory) =>
  c.savedName && c.name === categoryLabel(c.savedName) ? c.savedName : c.name.trim()

function toUpdate({ items, moves }: Edits): CategoriesUpdate {
  const names = new Map(items.map((c) => [c.key, nameToSave(c)]))
  return {
    categories: items.map((c) => ({ id: c.id, name: nameToSave(c), keywords: c.keywords, type: c.type })),
    deleted: [...moves].map(([id, key]) => ({ id, move_to: key === null ? null : (names.get(key) ?? null) })),
  }
}

/** The user's categories with their unsaved edits. `onSaved` gets the new category names. */
export function useCategoryEditor(onSaved: (names: string[]) => void) {
  const showToast = useToast()
  const [saved, setSaved] = useState<Category[] | null>(null)
  const [edits, setEdits] = useState<Edits>({ items: [], moves: new Map() })
  const [failed, setFailed] = useState(false)
  const [saving, setSaving] = useState(false)

  const hasChanges =
    saved !== null && JSON.stringify(toUpdate(edits)) !== JSON.stringify(toUpdate(startEdits(saved)))
  useLeaveWarning(hasChanges)

  const show = useCallback((categories: Category[]) => {
    setSaved(categories)
    setEdits(startEdits(categories))
  }, [])

  const load = useCallback(async () => {
    setFailed(false)
    try {
      show(await getCategories())
    } catch (error) {
      showToast(errorMessage(error), 'error')
      setFailed(true)
    }
  }, [show, showToast])

  const setItems = (change: (items: EditedCategory[]) => EditedCategory[]) =>
    setEdits((current) => ({ ...current, items: change(current.items) }))

  /** Adds an empty category at the top and returns its key. */
  function add(): string {
    const key = crypto.randomUUID?.() ?? `new-${Date.now()}`
    setItems((items) => [{ key, id: null, savedName: '', name: '', keywords: [], type: 'spending' }, ...items])
    return key
  }

  const update = (key: string, change: Partial<Pick<EditedCategory, 'name' | 'keywords' | 'type'>>) =>
    setItems((items) => items.map((c) => (c.key === key ? { ...c, ...change } : c)))

  /** Moves a category one place up (-1) or down (1). */
  const move = (key: string, step: -1 | 1) =>
    setItems((items) => {
      const from = items.findIndex((c) => c.key === key)
      const to = from + step
      if (to < 0 || to >= items.length) return items
      const next = [...items]
      ;[next[from], next[to]] = [next[to], next[from]]
      return next
    })

  /** Deletes a category. Its transactions go to `target`, or become uncategorised when null. */
  const remove = (key: string, target: string | null) =>
    setEdits(({ items, moves }) => {
      const removed = items.find((c) => c.key === key)
      // Transactions already waiting to move here go to the new place instead
      const next = new Map([...moves].map(([id, to]) => [id, to === key ? target : to]))
      if (removed?.id != null) next.set(removed.id, target)
      return { items: items.filter((c) => c.key !== key), moves: next }
    })

  const discard = () => setEdits(startEdits(saved ?? []))

  async function save() {
    setSaving(true)
    try {
      const { categories, updated } = await saveCategories(toUpdate(edits))
      show(categories)
      showToast(`Categories saved. ${sortedMessage(updated)}`, 'success')
      onSaved(categories.map((c) => c.name))
    } catch (error) {
      showToast(errorMessage(error), 'error')
    } finally {
      setSaving(false)
    }
  }

  return { items: edits.items, loaded: saved !== null, failed, hasChanges, saving, load, add, update, move, remove, discard, save }
}

export type CategoryEditor = ReturnType<typeof useCategoryEditor>
