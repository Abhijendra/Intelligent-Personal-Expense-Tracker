import type { Transaction } from '../../api/types'
import { AUTO } from '../../hooks/useCategoryDrafts'
import { categoryLabel } from '../../lib/format'

interface Props {
  transaction: Transaction
  investmentCategories: string[]
  draft: string | undefined // the choice that is not saved yet
  disabled: boolean
  onChange: (choice: string | null) => void // null: back to the saved choice
}

/** For money received: is it new money, or an investment coming back? */
export default function DepositSelect({ transaction, investmentCategories, draft, disabled, onChange }: Props) {
  const saved = investmentCategories.includes(transaction.category) ? transaction.category : AUTO
  const state = draft !== undefined ? ' is-draft' : saved !== AUTO ? ' is-manual' : ''

  return (
    <select
      className={`category-select${state}`}
      title={draft !== undefined ? 'Not saved yet' : 'Pick an investment if this is your own money coming back'}
      aria-label={`Type of money from ${transaction.beneficiary}`}
      value={draft ?? saved}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value === saved ? null : e.target.value)}
    >
      <option value={AUTO}>Money in</option>
      {investmentCategories.map((name) => (
        <option key={name} value={name}>
          {categoryLabel(name)}
        </option>
      ))}
    </select>
  )
}
