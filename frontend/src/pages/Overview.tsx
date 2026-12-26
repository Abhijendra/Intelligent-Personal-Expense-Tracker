import {
  ArrowDownLeft, ArrowDownRight, ArrowRight, ArrowUpRight, ChartColumn, CircleHelp, Store, TrendingUp, type LucideIcon,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { useShell } from '../context/shell'
import CategoryList from '../components/dashboard/CategoryList'
import PeriodPicker from '../components/dashboard/PeriodPicker'
import SpendChart from '../components/dashboard/SpendChart'
import StatementUpload from '../components/dashboard/StatementUpload'
import TransactionRow from '../components/dashboard/TransactionRow'
import { linkTo, usePeriod } from '../hooks/usePeriod'
import { formatDate, previousRange, rangeLabel } from '../lib/dates'
import { formatMoney, payeeName, plural } from '../lib/format'
import { averageSpending, byCategory, byPayee, covers, needsCategory, receivedIn, resolveRange, spentIn, splitInvestments, timeline, UNCATEGORISED, within } from '../lib/insights'
import { toneClass, type Tone } from '../lib/tones'

function Change({ spent, before, period }: { spent: number; before: number; period: string }) {
  const change = Math.round(((spent - before) / before) * 100)
  if (change === 0) return <p className="change">About the same as {period}</p>
  const more = change > 0
  const Arrow = more ? ArrowUpRight : ArrowDownRight
  return (
    <p className="change">
      <span className={`change-badge ${more ? 'is-up' : 'is-down'}`}>
        <Arrow size={14} aria-hidden />
        {Math.abs(change)}% {more ? 'more' : 'less'}
      </span>
      than {period} ({formatMoney(before)})
    </p>
  )
}

function TileLabel({ Icon, tone, children }: { Icon: LucideIcon; tone: Tone; children: string }) {
  return (
    <dt>
      <span className={`category-icon tile-icon ${toneClass(tone)}`} aria-hidden>
        <Icon size={18} strokeWidth={1.75} />
      </span>
      {children}
    </dt>
  )
}

export default function Overview() {
  const { data, reload } = useShell()
  const { range, setRange } = usePeriod()
  const navigate = useNavigate()

  if (data.transactions.length === 0) {
    return (
      <div className="page page--narrow">
        <title>Overview — Spendly</title>
        <header className="page-header">
          <div>
            <h1>Welcome to Spendly</h1>
            <p>Import a bank statement to see where your money goes.</p>
          </div>
        </header>
        <StatementUpload onUploaded={reload} />
      </div>
    )
  }

  const transactions = within(data.transactions, range)
  const { everyday, investments } = splitInvestments(transactions, data.investment_categories)
  // Found with the investments included, so leaving them out doesn't shorten "All time"
  const days = resolveRange(transactions, range) ?? range
  const spent = spentIn(everyday)
  const categories = byCategory(everyday)
  const payees = byPayee(everyday)
  const { perDay, perMonth } = averageSpending(everyday, days)
  const returned = receivedIn(investments)
  const { unit, buckets } = timeline(everyday, days)
  // Keeps the two lists at the bottom about the same height: 8 of these rows are as tall as 7 categories
  const recent = transactions.slice(0, Math.min(Math.max(categories.length + 1, 6), 8))
  const toReview = transactions.filter(needsCategory)

  const before = previousRange(range)
  const previous = before && covers(data.transactions, before) ? before : null
  const spentBefore = previous
    ? spentIn(splitInvestments(within(data.transactions, previous), data.investment_categories).everyday)
    : 0

  return (
    <div className="page">
      <title>Overview — Spendly</title>
      <header className="page-header">
        <h1>Overview</h1>
        <PeriodPicker />
      </header>

      {transactions.length === 0 ? (
        <div className="card empty">
          <h2>Nothing in {rangeLabel(range)}</h2>
          <p>Your latest transaction is from {formatDate(data.transactions[0].date)}.</p>
          <button type="button" className="btn" onClick={() => setRange({ start: '', end: '' })}>
            Show all time
          </button>
        </div>
      ) : (
        <>
          <section className="card hero-card">
            <div className="hero-figures">
              <h2 className="hero-label">Total spent</h2>
              <p className="hero-total">{formatMoney(spent)}</p>
              {previous && spentBefore > 0 && (
                <Change spent={spent} before={spentBefore} period={rangeLabel(previous)} />
              )}
            </div>
            <SpendChart
              unit={unit}
              buckets={buckets}
              onSelect={(b) => (unit === 'month' ? setRange(b.range) : navigate(linkTo('/transactions', b.range)))}
            />
          </section>

          <dl className="tiles">
            <div className="card tile">
              <TileLabel Icon={ArrowDownLeft} tone="green">Money in</TileLabel>
              <dd>{formatMoney(receivedIn(everyday))}</dd>
            </div>
            <div className="card tile">
              <TileLabel Icon={TrendingUp} tone="teal">Invested</TileLabel>
              <dd>
                <Link to={linkTo('/transactions', range, { type: 'invested' })}>{formatMoney(spentIn(investments))}</Link>
              </dd>
              {returned > 0 && <dd className="tile-note">{formatMoney(returned)} returned</dd>}
            </div>
            <div className="card tile">
              <TileLabel Icon={ChartColumn} tone="indigo">
                {perMonth === null ? 'Average per day' : 'Average per month'}
              </TileLabel>
              <dd>{formatMoney(perMonth ?? perDay)}</dd>
              {perMonth !== null && <dd className="tile-note">{formatMoney(perDay)} per day</dd>}
            </div>
            <div className="card tile">
              <TileLabel Icon={Store} tone="amber">Paid the most to</TileLabel>
              <dd title={payees[0]?.name}>{payees[0] ? payeeName(payees[0].name) : '—'}</dd>
              {payees[0] && (
                <dd className="tile-note">
                  {formatMoney(payees[0].total)} in {plural(payees[0].count, 'payment')}
                </dd>
              )}
            </div>
          </dl>

          {toReview.length > 0 && (
            <Link className="notice" to={linkTo('/transactions', range, { category: UNCATEGORISED })}>
              <CircleHelp size={20} aria-hidden />
              <span>
                <strong>{plural(toReview.length, 'payment')} without a category</strong> worth{' '}
                {formatMoney(spentIn(toReview))}
              </span>
              <span className="notice-action">
                Review <ArrowRight size={16} aria-hidden />
              </span>
            </Link>
          )}

          <div className="columns">
            <section className="card">
              <header className="card-header">
                <h2>Where it went</h2>
              </header>
              {categories.length > 0 ? (
                <CategoryList categories={categories} range={range} />
              ) : (
                <p className="card-empty">No spending in this period.</p>
              )}
            </section>
            <section className="card">
              <header className="card-header">
                <h2>Latest transactions</h2>
                <Link to={linkTo('/transactions', range)} className="text-link">
                  View all
                </Link>
              </header>
              <ul className="txns">
                {recent.map((t) => (
                  <TransactionRow key={t.id} transaction={t} detail={formatDate(t.date)} investment={investments.includes(t)} />
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  )
}
