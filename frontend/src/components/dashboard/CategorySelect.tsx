import type { Transaction } from '../../api/types'
import { categoryLabel } from '../../lib/format'
import { needsCategory } from '../../lib/insights'

const AUTO = '__auto__' // same value as AUTO in app/api/transactions.py

interface Props {
  transaction: Transaction
  options: string[]
  draft: string | undefined // the choice that is not saved yet
  disabled: boolean
  onChange: (choice: string | null) => void // null: back to the saved category
}

export default function CategorySelect({ transaction, options, draft, disabled, onChange }: Props) {
  const { category, is_manual, beneficiary } = transaction

  let state = ''
  let title = is_manual ? 'Chosen by you' : 'Chosen automatically'
  if (draft !== undefined) {
    state = ' is-draft'
    title = `Not saved yet. Was: ${categoryLabel(category)}`
  } else if (needsCategory(transaction)) state = ' is-missing'
  else if (is_manual) state = ' is-manual'

  return (
    <select
      className={`category-select${state}`}
      title={title}
      aria-label={`Category for ${beneficiary}`}
      value={draft ?? category}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value === category ? null : e.target.value)}
    >
      <option value={AUTO}>Choose automatically</option>
      {/* Not a category that can be saved, but picking it again undoes an unsaved choice */}
      {!options.includes(category) && (
        <option value={category} disabled={draft === undefined}>
          {categoryLabel(category)}
        </option>
      )}
      {options.map((name) => (
        <option key={name} value={name}>
          {categoryLabel(name)}
        </option>
      ))}
    </select>
  )
}
