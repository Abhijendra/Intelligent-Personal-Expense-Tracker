import { useState } from 'react'
import { errorMessage, refreshCategories } from '../../api/client'
import type { CategoryResult, Transaction } from '../../api/types'
import { useToast } from '../../context/toast'
import CategorySelect from './CategorySelect'

interface Props {
  transactions: Transaction[]
  categoryOptions: string[]
  onCategorySaved: (id: number, result: CategoryResult) => void
  onRefreshed: () => void
}

export default function TransactionTable({ transactions, categoryOptions, onCategorySaved, onRefreshed }: Props) {
  const showToast = useToast()
  const [refreshing, setRefreshing] = useState(false)

  async function handleRefresh() {
    setRefreshing(true)
    try {
      await refreshCategories()
      onRefreshed()
    } catch (error) {
      showToast(errorMessage(error), 'error')
    } finally {
      setRefreshing(false)
    }
  }

  return (
    <div className="profile-card">
      <div className="profile-card-header">
        <div className="profile-section-title">Transaction History</div>
        <button
          className={`btn-refresh${refreshing ? ' is-loading' : ''}`}
          title="Re-run categorisation"
          aria-label="Re-run categorisation"
          type="button"
          disabled={refreshing}
          onClick={handleRefresh}
        >
          <span className="refresh-icon">↻</span>
        </button>
      </div>
      <div className="txn-scroll-area">
        <table className="expense-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Beneficiary</th>
              <th>Txn Note</th>
              <th>Category</th>
              <th className="amount-cell">Amount</th>
            </tr>
          </thead>
          <tbody>
            {transactions.map((t) => (
              <tr key={t.id}>
                <td>{t.date}</td>
                <td>{t.beneficiary}</td>
                <td>{t.txn_note}</td>
                <td>
                  {t.is_editable ? (
                    <CategorySelect transaction={t} options={categoryOptions} onSaved={onCategorySaved} />
                  ) : (
                    <span className="category-badge">{t.category}</span>
                  )}
                </td>
                <td className="amount-cell">{t.amount}</td>
              </tr>
            ))}
            {transactions.length === 0 && (
              <tr>
                <td colSpan={5} className="txn-empty">
                  No transactions found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
