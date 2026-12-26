// Works out every figure on the overview from the list of transactions.
// It runs in the browser, so changing the period is instant.
import type { Transaction } from '../api/types'
import { addDays, countDays, formatDate, formatDayShort, formatMonth, formatMonthShort, inRange, isIsoDate, monthRange, today, type Range } from './dates'

export const UNCATEGORISED = 'Uncategorised' // same text as app/services/profile.py
const SHOWN_LAST = ['Miscellaneous', UNCATEGORISED]
const DAILY_UP_TO = 45 // longer periods are charted by month
const DAYS_PER_MONTH = 365.25 / 12

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0)

export const spentIn = (transactions: Transaction[]) => sum(transactions.map((t) => t.withdrawn))
export const receivedIn = (transactions: Transaction[]) => sum(transactions.map((t) => t.deposited))

export const within = (transactions: Transaction[], range: Range) => transactions.filter((t) => inRange(t.date, range))

/** Investments leave the account but are still the user's money, so they are kept out of spending and money in. */
export function splitInvestments(transactions: Transaction[], investmentCategories: string[]) {
  const isInvestment = (t: Transaction) => investmentCategories.includes(t.category)
  return {
    everyday: transactions.filter((t) => !isInvestment(t)),
    investments: transactions.filter(isInvestment),
  }
}

export const needsCategory = (t: Transaction) => t.is_editable && t.category === UNCATEGORISED

/** Fills in the open ends of a range with the first and last transaction dates. */
export function resolveRange(transactions: Transaction[], range: Range): Range | null {
  const dates = transactions.map((t) => t.date).filter(isIsoDate).sort()
  const start = range.start || dates[0]
  const end = range.end || dates.at(-1)
  return start && end && start <= end ? { start, end } : null
}

/** False when the statements start partway through the range: comparing with it would mislead. */
export function covers(transactions: Transaction[], range: Range): boolean {
  const history = resolveRange(transactions, { start: '', end: '' })
  return history !== null && history.start <= range.start
}

/**
 * Average spending over the days so far, so a month in progress isn't understated.
 * perMonth is null when there are too few days for it to mean much.
 */
export function averageSpending(transactions: Transaction[], range: Range, now = today()) {
  const full = resolveRange(transactions, range)
  if (!full) return { perDay: 0, perMonth: null }
  const end = full.end > now && full.start <= now ? now : full.end
  const days = countDays(full.start, end)
  const perDay = spentIn(transactions) / days
  return { perDay, perMonth: days > DAILY_UP_TO ? perDay * DAYS_PER_MONTH : null }
}

export interface Group {
  name: string
  total: number
  count: number
  share: number // 0 to 1
}

function groupSpending(transactions: Transaction[], keyOf: (t: Transaction) => string): Group[] {
  const groups = new Map<string, { total: number; count: number }>()
  for (const t of transactions) {
    if (t.withdrawn <= 0) continue
    const group = groups.get(keyOf(t)) ?? { total: 0, count: 0 }
    groups.set(keyOf(t), { total: group.total + t.withdrawn, count: group.count + 1 })
  }
  const overall = spentIn(transactions)
  return [...groups]
    .map(([name, group]) => ({ name, ...group, share: group.total / overall }))
    .sort((a, b) => b.total - a.total)
}

/** Largest first, but "Miscellaneous" and "Uncategorised" always come last. */
export const byCategory = (transactions: Transaction[]) =>
  groupSpending(transactions, (t) => t.category).sort(
    (a, b) => SHOWN_LAST.indexOf(a.name) - SHOWN_LAST.indexOf(b.name),
  )

const LIST_ROWS = 7 // rows in the overview's category list, counting the "more" row

/** The categories to show first, and the smaller ones behind the "more" row. */
export function splitCategories(categories: Group[]): { top: Group[]; rest: Group[] } {
  if (categories.length <= LIST_ROWS) return { top: categories, rest: [] }
  // Uncategorised always stays visible: it needs the user's attention
  const uncategorised = categories.filter((c) => c.name === UNCATEGORISED)
  const others = categories.filter((c) => c.name !== UNCATEGORISED)
  const count = LIST_ROWS - 1 - uncategorised.length
  return { top: [...others.slice(0, count), ...uncategorised], rest: others.slice(count) }
}

export const byPayee = (transactions: Transaction[]) => groupSpending(transactions, (t) => t.beneficiary)

export interface Bucket {
  range: Range
  label: string // under the bar
  title: string // in the tooltip
  value: number
}

/** One bar per day for short periods, one per month for longer ones. Quiet periods stay as zeros. */
export function timeline(transactions: Transaction[], range: Range): { unit: 'day' | 'month'; buckets: Bucket[] } {
  const full = resolveRange(transactions, range)
  if (!full) return { unit: 'month', buckets: [] }

  const unit = countDays(full.start, full.end) <= DAILY_UP_TO ? 'day' : 'month'
  const keyOf = (iso: string) => (unit === 'day' ? iso : iso.slice(0, 7))

  const totals = new Map<string, number>()
  for (const t of transactions) totals.set(keyOf(t.date), (totals.get(keyOf(t.date)) ?? 0) + t.withdrawn)

  const buckets: Bucket[] = []
  let day = full.start
  while (day <= full.end) {
    const bucket = unit === 'day' ? { start: day, end: day } : monthRange(day)
    buckets.push({
      range: bucket,
      label: unit === 'day' ? formatDayShort(day) : formatMonthShort(day),
      title: unit === 'day' ? formatDate(day) : formatMonth(day),
      value: totals.get(keyOf(day)) ?? 0,
    })
    day = addDays(bucket.end, 1)
  }
  return { unit, buckets }
}

/** A round number at or above `value`, so the chart's axis labels are easy to read. */
export function niceMax(value: number): number {
  if (value <= 0) return 1
  const power = 10 ** Math.floor(Math.log10(value))
  return [1, 1.5, 2, 3, 4, 5, 6, 8, 10].map((step) => step * power).find((max) => max >= value)!
}
