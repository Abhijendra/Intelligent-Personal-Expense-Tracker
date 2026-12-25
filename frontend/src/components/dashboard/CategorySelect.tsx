import { useState } from 'react'
import { errorMessage, setTransactionCategory } from '../../api/client'
import type { CategoryResult, Transaction } from '../../api/types'
import { useToast } from '../../context/toast'
import { categoryLabel } from '../../lib/format'
import { needsCategory } from '../../lib/insights'

const AUTO = '__auto__' // same value as AUTO in app/api/transactions.py

interface Props {
  transaction: Transaction
  options: string[]
  onSaved: (id: number, result: CategoryResult) => void
}

export default function CategorySelect({ transaction, options, onSaved }: Props) {
  const showToast = useToast()
  const [pending, setPending] = useState<string | null>(null) // the choice being saved
  const { id, category, is_manual, beneficiary } = transaction

  async function handleChange(choice: string) {
    setPending(choice)
    try {
      onSaved(id, await setTransactionCategory(id, choice))
    } catch (error) {
      showToast(errorMessage(error), 'error')
    } finally {
      setPending(null) // back to the saved category, whether it changed or not
    }
  }

  return (
    <select
      className={`category-select${is_manual ? ' is-manual' : ''}${needsCategory(transaction) ? ' is-missing' : ''}`}
      title={is_manual ? 'Chosen by you' : 'Chosen automatically'}
      aria-label={`Category for ${beneficiary}`}
      value={pending ?? category}
      disabled={pending !== null}
      onChange={(e) => handleChange(e.target.value)}
    >
      <option value={AUTO}>Choose automatically</option>
      {!options.includes(category) && (
        <option value={category} disabled>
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
