import { keywordMatches } from '../lib/keywords'
import { expect, test } from 'vitest'
import type { Transaction } from '../api/types'
import { monthRange, previousRange, rangeLabel } from '../lib/dates'
import { categoryLabel, formatMoneyShort, payeeName } from '../lib/format'
import { averageSpending, byCategory, covers, niceMax, spentIn, splitCategories, splitInvestments, timeline } from '../lib/insights'
import { categoryTone } from '../lib/tones'

let nextId = 1
const spend = (date: string, withdrawn: number, category = 'food'): Transaction => ({
  id: nextId++, date, beneficiary: 'Shop', txn_note: '', category, is_editable: true, is_manual: false, amount: '', withdrawn, deposited: 0,
})

test('months have the right last day, also across a year', () => {
  expect(monthRange('2028-02-10')).toEqual({ start: '2028-02-01', end: '2028-02-29' })
  expect(monthRange('2026-01-31', -1)).toEqual({ start: '2025-12-01', end: '2025-12-31' })
})

test('a finished month is compared with the whole month before', () => {
  expect(previousRange(monthRange('2026-03-01'), '2026-06-15')).toEqual({ start: '2026-02-01', end: '2026-02-28' })
})

test('a month in progress is compared with the same days of the last one', () => {
  expect(previousRange(monthRange('2026-12-01'), '2026-12-25')).toEqual({ start: '2026-11-01', end: '2026-11-25' })
  // February has no 30th
  expect(previousRange(monthRange('2026-03-01'), '2026-03-30')).toEqual({ start: '2026-02-01', end: '2026-02-28' })
})

test('other periods are compared with the same number of days before', () => {
  expect(previousRange({ start: '2026-04-11', end: '2026-04-20' }, '2026-06-01')).toEqual({ start: '2026-04-01', end: '2026-04-10' })
  expect(previousRange({ start: '', end: '2026-04-20' })).toBeNull()
})

test('periods have readable names', () => {
  expect(rangeLabel({ start: '', end: '' })).toBe('All time')
  expect(rangeLabel(monthRange('2026-04-05'))).toBe('April 2026')
  expect(rangeLabel({ start: '2025-11-01', end: '2025-11-25' })).toBe('1–25 Nov 2025')
})

test('long periods are charted by month, with quiet months as zero', () => {
  const { unit, buckets } = timeline([spend('2026-01-15', 10), spend('2026-03-20', 30)], { start: '', end: '' })
  expect(unit).toBe('month')
  expect(buckets.map((b) => b.value)).toEqual([10, 0, 30])
})

test('a single month is charted by day', () => {
  const { unit, buckets } = timeline([spend('2026-04-02', 10), spend('2026-04-02', 5)], monthRange('2026-04-01'))
  expect(unit).toBe('day')
  expect(buckets).toHaveLength(30)
  expect(buckets[1].value).toBe(15)
})

test('dates the parser could not read do not break the chart', () => {
  expect(timeline([spend('unknown', 10)], { start: '', end: '' }).buckets).toEqual([])
})

test('the daily average ignores days that have not happened yet', () => {
  const average = averageSpending([spend('2026-12-02', 100)], monthRange('2026-12-01'), '2026-12-10')
  expect(average).toEqual({ perDay: 10, perMonth: null })
})

test('the monthly average needs more than 45 days so far', () => {
  const year = { start: '2026-01-01', end: '2026-12-31' }
  const perMonth = (now: string) => averageSpending([spend('2026-01-05', 3650)], year, now).perMonth
  expect(perMonth('2026-02-14')).toBeNull() // day 45
  expect(perMonth('2026-02-15')).not.toBeNull()
  expect(perMonth('2027-01-01')).toBeCloseTo(304.375) // 10 a day
})

test('a period is only comparable if the history covers all of it', () => {
  const history = [spend('2026-02-01', 10), spend('2026-01-20', 10)]
  expect(covers(history, monthRange('2026-02-01'))).toBe(true)
  expect(covers(history, monthRange('2026-01-01'))).toBe(false)
})

test('categories are ranked, with the unsorted ones last', () => {
  const groups = byCategory([
    spend('2026-04-01', 500, 'Uncategorised'), spend('2026-04-01', 400, 'Miscellaneous'),
    spend('2026-04-01', 10, 'food'), spend('2026-04-01', 90, 'travel'),
  ])
  expect(groups.map((g) => g.name)).toEqual(['travel', 'food', 'Miscellaneous', 'Uncategorised'])
  expect(groups[0].share).toBeCloseTo(0.09)
})

test('investments are kept apart from everyday spending', () => {
  const all = [spend('2026-04-01', 5000, 'Stocks'), spend('2026-04-02', 100), spend('2026-04-03', 20, 'Uncategorised')]
  const { everyday, investments } = splitInvestments(all, ['Stocks'])
  expect([spentIn(everyday), spentIn(investments)]).toEqual([120, 5000])
})

test('values are written for people', () => {
  expect(formatMoneyShort(150000)).toBe('₹1.5L')
  expect(categoryLabel('family_kids')).toBe('Family & kids')
  expect(payeeName('ZOMATO LIMITED')).toBe('Zomato Limited')
  expect(payeeName('AMIT KUMAR')).toBe('Amit Kumar')
  expect(payeeName('HDFC BANK')).toBe('HDFC Bank')
  expect(niceMax(4210)).toBe(5000)
})

// The same cases as test_keyword_matches in tests/test_categories.py
test.each([
  ['RD', 'CREDIT CARD', false],
  ['RD', 'rd-instalment', true],
  ['egg', '12 EGGS', true],
  ['egg', 'eggplant', false],
  ['gas', 'GAS_BILL2', true],
  ['uber', 'UBERINDIA', true],
  ['a.b', 'axb', false],
])('keyword %s in %s: %s', (keyword, text, expected) => {
  expect(keywordMatches(keyword, text)).toBe(expected)
})

test('small categories go behind the "more" row, but Uncategorised never does', () => {
  const groups = (...names: string[]) => names.map((name) => ({ name, total: 1, count: 1, share: 0 }))
  const names = ({ top, rest }: ReturnType<typeof splitCategories>) => [top, rest].map((g) => g.map((c) => c.name).join(''))
  expect(names(splitCategories(groups(...'abcdefg')))).toEqual(['abcdefg', ''])
  expect(names(splitCategories(groups(...'abcdefgh')))).toEqual(['abcdef', 'gh'])
  expect(names(splitCategories(groups(...'abcdefg', 'Uncategorised')))).toEqual(['abcdeUncategorised', 'fg'])
})

test('every category gets a colour, and only Uncategorised is grey', () => {
  expect(categoryTone('food')).toBe('coral')
  expect(categoryTone('Uncategorised')).toBe('grey')
  for (const name of ['My trips', 'constructor', 'खाना']) {
    expect(['indigo', 'coral', 'teal', 'amber', 'plum', 'sky']).toContain(categoryTone(name))
  }
})
