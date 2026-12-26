import { ArrowDown, ArrowUp, ChevronDown, Plus, Trash2, X } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import type { CategoryType, Transaction } from '../../api/types'
import type { CategoryEditor, EditedCategory } from '../../hooks/useCategoryEditor'
import { plural } from '../../lib/format'
import { countMatches } from '../../lib/keywords'
import CategoryIcon from './CategoryIcon'

const TYPES: { value: CategoryType; label: string }[] = [
  { value: 'spending', label: 'Spending' },
  { value: 'investment', label: 'Investment' },
]

interface Props {
  category: EditedCategory
  editor: CategoryEditor
  transactions: Transaction[]
  open: boolean
  onToggle: () => void
}

/** One category: a row that opens to show its name, keywords and the delete button. */
export default function CategoryCard({ category, editor, transactions, open, onToggle }: Props) {
  const { items, saving } = editor
  const { key, name, savedName, keywords, type } = category
  const id = useId()
  const [keyword, setKeyword] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [target, setTarget] = useState('')

  const title = name.trim() || 'New category'
  const index = items.indexOf(category)
  const used = savedName ? transactions.filter((t) => t.is_editable && t.category === savedName).length : 0
  const typed = keyword.trim()
  const exists = keywords.some((k) => k.toLowerCase() === typed.toLowerCase())

  let hint = 'Payments with this word in their name or note go into this category.'
  if (exists) hint = 'Already in the list.'
  else if (typed.length === 1) hint = 'Use at least 2 characters.'
  else if (typed) hint = `Matches ${plural(countMatches(typed, transactions), 'payment')}`

  function addKeyword(e: FormEvent) {
    e.preventDefault()
    if (typed.length < 2 || exists) return
    editor.update(key, { keywords: [...keywords, typed] })
    setKeyword('')
  }

  return (
    <li className="editor-item">
      <div className="editor-row">
        <button type="button" className="editor-toggle" aria-expanded={open} aria-controls={id} onClick={onToggle}>
          <CategoryIcon name={savedName} />
          <span className="txn-text">
            <span className="txn-name">{title}</span>
            <span className="txn-detail">
              {plural(keywords.length, 'keyword')} · {plural(used, 'payment')}
              {type === 'investment' && ' · Investment'}
            </span>
          </span>
          <ChevronDown size={18} aria-hidden />
        </button>
        <button
          type="button"
          className="btn btn--quiet btn--icon"
          aria-label={`Move ${title} up`}
          disabled={index === 0 || saving}
          onClick={() => editor.move(key, -1)}
        >
          <ArrowUp size={18} aria-hidden />
        </button>
        <button
          type="button"
          className="btn btn--quiet btn--icon"
          aria-label={`Move ${title} down`}
          disabled={index === items.length - 1 || saving}
          onClick={() => editor.move(key, 1)}
        >
          <ArrowDown size={18} aria-hidden />
        </button>
      </div>

      {open && (
        <fieldset id={id} className="editor-body" disabled={saving}>
          <label htmlFor={`${id}-name`}>Name</label>
          <input
            id={`${id}-name`}
            className="input"
            maxLength={40}
            autoFocus={!savedName && !name}
            value={name}
            onChange={(e) => editor.update(key, { name: e.target.value })}
          />

          <span id={`${id}-type`} className="editor-label">
            Type
          </span>
          <div className="segmented editor-type" role="group" aria-labelledby={`${id}-type`}>
            {TYPES.map((t) => (
              <button
                key={t.value}
                type="button"
                aria-pressed={type === t.value}
                onClick={() => editor.update(key, { type: t.value })}
              >
                {t.label}
              </button>
            ))}
          </div>
          <p className="editor-hint">
            {type === 'investment'
              ? 'Shown as “Invested” on the overview, not as spending.'
              : 'Counted in your total spent.'}
          </p>

          <label htmlFor={`${id}-keyword`}>Keywords</label>
          {keywords.length > 0 && (
            <ul className="chips">
              {keywords.map((k) => (
                <li className="chip" key={k}>
                  {k}
                  <button
                    type="button"
                    aria-label={`Remove ${k}`}
                    onClick={() => editor.update(key, { keywords: keywords.filter((other) => other !== k) })}
                  >
                    <X size={14} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <form className="keyword-form" onSubmit={addKeyword}>
            <input
              id={`${id}-keyword`}
              className="input"
              maxLength={100}
              placeholder="Add a keyword, e.g. zomato"
              aria-describedby={`${id}-hint`}
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
            />
            <button type="submit" className="btn" disabled={typed.length < 2 || exists}>
              <Plus size={16} aria-hidden />
              Add
            </button>
          </form>
          <p id={`${id}-hint`} className="editor-hint" aria-live="polite">
            {hint}
          </p>

          {confirming ? (
            <div className="editor-delete">
              <label htmlFor={`${id}-target`}>Move its {plural(used, 'payment')} to</label>
              <select
                id={`${id}-target`}
                className="input select"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              >
                <option value="">Sort automatically</option>
                {items
                  .filter((c) => c.key !== key && c.name.trim())
                  .map((c) => (
                    <option key={c.key} value={c.key}>
                      {c.name}
                    </option>
                  ))}
              </select>
              <button type="button" className="btn btn--danger" onClick={() => editor.remove(key, target || null)}>
                Delete category
              </button>
              <button type="button" className="btn btn--quiet" onClick={() => setConfirming(false)}>
                Cancel
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="btn btn--quiet btn--danger editor-remove"
              disabled={items.length === 1}
              onClick={() => (used > 0 ? setConfirming(true) : editor.remove(key, null))}
            >
              <Trash2 size={16} aria-hidden />
              Delete category
            </button>
          )}
        </fieldset>
      )}
    </li>
  )
}
