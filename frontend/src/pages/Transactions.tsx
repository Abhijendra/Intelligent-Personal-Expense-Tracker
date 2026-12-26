import { RefreshCw, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { errorMessage, refreshCategories } from '../api/client'
import type { Transaction } from '../api/types'
import { useShell } from '../context/shell'
import CategorySelect from '../components/dashboard/CategorySelect'
import DepositSelect from '../components/dashboard/DepositSelect'
import PeriodPicker from '../components/dashboard/PeriodPicker'
import TransactionRow from '../components/dashboard/TransactionRow'
import SaveBar from '../components/SaveBar'
import { useToast } from '../context/toast'
import { usePeriod, withRange } from '../hooks/usePeriod'
import { formatDay } from '../lib/dates'
import { categoryLabel, formatMoney, plural, sortedMessage } from '../lib/format'
import { receivedIn, spentIn, splitInvestments, UNCATEGORISED, within } from '../lib/insights'

const PAGE_SIZE = 100
const TYPES = [
  { value: '', label: 'All' },
  { value: 'spent', label: 'Spent' },
  { value: 'received', label: 'Received' },
  { value: 'invested', label: 'Invested' },
]

function groupByDay(transactions: Transaction[]): [string, Transaction[]][] {
  const days = new Map<string, Transaction[]>()
  for (const t of transactions) days.set(t.date, [...(days.get(t.date) ?? []), t])
  return [...days]
}

export default function Transactions() {
  const { data, reload, categoryDrafts } = useShell()
  const { drafts, saving, setDraft, discardDrafts, saveDrafts } = categoryDrafts
  const { range } = usePeriod()
  const [params, setParams] = useSearchParams()
  const showToast = useToast()
  const [refreshing, setRefreshing] = useState(false)
  const searchRef = useRef<HTMLInputElement>(null)

  // Not in the URL: updating it on every key press is slow enough to lose letters
  const [query, setQuery] = useState('')
  const category = params.get('category') ?? ''
  const type = params.get('type') ?? ''

  // "Show more" applies to one set of filters; changing any of them starts again
  const filterKey = `${params}|${query}`
  const [more, setMore] = useState({ filterKey, count: PAGE_SIZE })
  const visible = more.filterKey === filterKey ? more.count : PAGE_SIZE

  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      const typing = (e.target as HTMLElement).closest('input, select, textarea')
      if (e.key !== '/' || typing || e.ctrlKey || e.metaKey) return
      e.preventDefault()
      searchRef.current?.focus()
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [])

  function setFilter(name: string, value: string) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        if (value) next.set(name, value)
        else next.delete(name)
        return next
      },
      { replace: true },
    )
  }

  function clearFilters() {
    setQuery('')
    setParams(withRange(new URLSearchParams(), range))
  }

  async function handleRefresh() {
    setRefreshing(true)
    try {
      const { updated } = await refreshCategories()
      showToast(sortedMessage(updated), 'success')
      reload()
    } catch (error) {
      showToast(errorMessage(error), 'error')
    } finally {
      setRefreshing(false)
    }
  }

  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  const investmentCategories = data.investment_categories
  const isInvestment = (t: Transaction) => investmentCategories.includes(t.category)
  const typeOf = (t: Transaction) => (isInvestment(t) ? 'invested' : t.withdrawn > 0 ? 'spent' : 'received')
  const matches = within(data.transactions, range).filter((t) => {
    const text = `${t.beneficiary} ${t.txn_note} ${categoryLabel(t.category)} ${t.withdrawn || t.deposited}`.toLowerCase()
    return (
      words.every((word) => text.includes(word)) &&
      // Money received has no category, unless it is an investment coming back
      (!category || (t.category === category && (t.is_editable || isInvestment(t)))) &&
      (!type || type === typeOf(t))
    )
  })
  const { everyday, investments } = splitInvestments(matches, investmentCategories)
  const received = receivedIn(everyday)
  const invested = spentIn(investments)
  const returned = receivedIn(investments)
  const filtered = Boolean(query || category || type)

  return (
    <div className="page">
      <title>Transactions — Spendly</title>
      <header className="page-header">
        <h1>Transactions</h1>
        <PeriodPicker />
      </header>

      <div className="toolbar">
        <div className="search">
          <Search size={18} aria-hidden />
          <input
            ref={searchRef}
            className="input"
            type="search"
            placeholder="Search name, note or amount"
            aria-label="Search transactions"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <kbd aria-hidden>/</kbd>
        </div>
        <select
          className="input select"
          aria-label="Filter by category"
          value={category}
          onChange={(e) => setFilter('category', e.target.value)}
        >
          <option value="">All categories</option>
          {[...data.category_options, UNCATEGORISED].map((name) => (
            <option key={name} value={name}>
              {categoryLabel(name)}
            </option>
          ))}
        </select>
        <div className="segmented" role="group" aria-label="Type">
          {TYPES.map((t) => (
            <button key={t.label} type="button" aria-pressed={type === t.value} onClick={() => setFilter('type', t.value)}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="summary">
        <p aria-live="polite">
          <strong>{plural(matches.length, 'transaction')}</strong> · {formatMoney(spentIn(everyday))} spent
          {received > 0 && ` · ${formatMoney(received)} received`}
          {invested > 0 && ` · ${formatMoney(invested)} invested`}
          {returned > 0 && ` · ${formatMoney(returned)} returned`}
        </p>
        <button
          type="button"
          className="btn btn--quiet"
          title="Sort all transactions into categories again. Your own choices are kept."
          disabled={refreshing}
          onClick={handleRefresh}
        >
          <RefreshCw size={16} className={refreshing ? 'spin' : undefined} aria-hidden />
          {refreshing ? 'Updating categories…' : 'Update categories'}
        </button>
      </div>

      {matches.length === 0 ? (
        <div className="card empty">
          <h2>No transactions found</h2>
          <p>{filtered ? 'Try a different search or remove a filter.' : 'There is nothing in this period.'}</p>
          {filtered && (
            <button type="button" className="btn" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </div>
      ) : (
        <div className="card days">
          {groupByDay(matches.slice(0, visible)).map(([date, transactions]) => (
            <section key={date}>
              <h2 className="day">{formatDay(date)}</h2>
              <ul className="txns">
                {transactions.map((t) => (
                  <TransactionRow key={t.id} transaction={t} detail={t.txn_note} investment={isInvestment(t)}>
                    {t.is_editable ? (
                      <CategorySelect
                        transaction={t}
                        options={data.category_options}
                        draft={drafts.get(t.id)}
                        disabled={saving}
                        onChange={(choice) => setDraft(t.id, choice)}
                      />
                    ) : (
                      investmentCategories.length > 0 && (
                        <DepositSelect
                          transaction={t}
                          investmentCategories={investmentCategories}
                          draft={drafts.get(t.id)}
                          disabled={saving}
                          onChange={(choice) => setDraft(t.id, choice)}
                        />
                      )
                    )}
                  </TransactionRow>
                ))}
              </ul>
            </section>
          ))}
          {matches.length > visible && (
            <button
              type="button"
              className="btn show-more"
              onClick={() => setMore({ filterKey, count: visible + PAGE_SIZE })}
            >
              Show more ({(matches.length - visible).toLocaleString('en-IN')} left)
            </button>
          )}
        </div>
      )}

      {(matches.length > 0 || drafts.size > 0) && (
        <SaveBar
          label="Category changes"
          message={
            drafts.size > 0 ? plural(drafts.size, 'unsaved change') : 'Pick categories, then save them together.'
          }
          hasChanges={drafts.size > 0}
          saving={saving}
          onDiscard={discardDrafts}
          onSave={saveDrafts}
        />
      )}
    </div>
  )
}
