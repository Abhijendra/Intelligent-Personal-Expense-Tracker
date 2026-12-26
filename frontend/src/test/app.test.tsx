import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import type { CategoriesUpdate, Dashboard } from '../api/types'
import App from '../App'

const USER = { name: 'Test User', email: 'test@example.com', initials: 'TU' }

const DASHBOARD: Dashboard = {
  stats: { total_spent: '₹100.00', transaction_count: 2, top_category: 'food' },
  transactions: [
    { id: 1, date: '2026-04-10', beneficiary: 'Zomato', txn_note: 'dinner', category: 'food', is_editable: true, is_manual: false, amount: '₹100.00', withdrawn: 100, deposited: 0 },
    { id: 2, date: '2026-04-09', beneficiary: 'Employer', txn_note: 'refund', category: 'Uncategorised', is_editable: false, is_manual: false, amount: '₹0.00', withdrawn: 0, deposited: 50 },
  ],
  categories: [{ name: 'food', amount: '₹100.00', value: 100, pct: 100, is_misc: false }],
  monthly: [{ month: '2026-04', value: 100 }],
  category_options: ['food', 'travel'],
  investment_categories: [],
  uploads: [],
}

type Reply = { status?: number; body: unknown }
let replies: Record<string, Reply>
let requests: string[]
let saved: CategoriesUpdate | undefined // the last category list sent to the server

beforeEach(() => {
  requests = []
  saved = undefined
  replies = { '/api/me': { body: USER }, '/api/dashboard': { body: DASHBOARD } }
  vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
    requests.push(url)
    if (options?.method === 'PUT') saved = JSON.parse(String(options.body))
    const path = url.split('?')[0]
    const reply = replies[`${options?.method ?? 'GET'} ${path}`] ?? replies[path] ?? { status: 404, body: {} }
    return new Response(JSON.stringify(reply.body), { status: reply.status ?? 200 })
  })
})

function openPage(path: string) {
  window.history.replaceState(null, '', path)
  render(<App />)
}

test('signed-out visitors are sent to the login page', async () => {
  replies['/api/me'] = { status: 401, body: { detail: 'Please sign in.' } }
  openPage('/profile')
  expect(await screen.findByText('Welcome back')).toBeVisible()
  expect(window.location.pathname).toBe('/login')
})

test('a wrong password shows the error, a correct one opens the dashboard', async () => {
  replies['/api/me'] = { status: 401, body: { detail: 'Please sign in.' } }
  replies['/api/login'] = { status: 401, body: { detail: 'Invalid email or password.' } }
  openPage('/login')
  await userEvent.type(await screen.findByLabelText('Email address'), 'test@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'secret')
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.')

  replies['/api/login'] = { body: USER }
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByRole('heading', { name: 'Overview' })).toBeVisible()
  expect(window.location.pathname).toBe('/overview')
})

test('a new user can create an account from the login page', async () => {
  replies['/api/me'] = { status: 401, body: { detail: 'Please sign in.' } }
  replies['/api/signup'] = { status: 409, body: { detail: 'An account with that email already exists.' } }
  openPage('/login')
  await userEvent.click(await screen.findByRole('link', { name: 'Create an account' }))
  expect(window.location.pathname).toBe('/signup')
  await userEvent.type(screen.getByLabelText('Name'), 'Test User')
  await userEvent.type(screen.getByLabelText('Email address'), 'test@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'long-enough')
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('already exists')

  replies['/api/signup'] = { status: 201, body: USER }
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect(await screen.findByRole('heading', { name: 'Overview' })).toBeVisible()
  expect(window.location.pathname).toBe('/overview')
})

test('an expired session returns to the login page', async () => {
  replies['/api/dashboard'] = { status: 401, body: { detail: 'Please sign in.' } }
  openPage('/profile')
  expect(await screen.findByText('Welcome back')).toBeVisible()
})

test('the old dashboard address still works', async () => {
  openPage('/profile')
  expect(await screen.findByRole('heading', { name: 'Overview' })).toBeVisible()
  expect(window.location.pathname).toBe('/overview')
})

test('the period is kept in the URL and can be cleared', async () => {
  openPage('/overview?start_date=2026-04-10')
  await userEvent.click(await screen.findByRole('button', { name: /Period/ }))
  expect(screen.getByLabelText('From')).toHaveValue('2026-04-10')
  await userEvent.type(screen.getByLabelText('To'), '2026-04-12')
  await userEvent.click(screen.getByRole('button', { name: 'Apply dates' }))
  expect(window.location.search).toBe('?start_date=2026-04-10&end_date=2026-04-12')

  await userEvent.click(screen.getByRole('button', { name: /Period/ }))
  await userEvent.click(screen.getByRole('button', { name: 'All time' }))
  expect(window.location.search).toBe('')
})

test('a period that ends before it starts is refused', async () => {
  openPage('/overview')
  await userEvent.click(await screen.findByRole('button', { name: /Period/ }))
  await userEvent.type(screen.getByLabelText('From'), '2026-04-30')
  await userEvent.type(screen.getByLabelText('To'), '2026-04-01')
  await userEvent.click(screen.getByRole('button', { name: 'Apply dates' }))
  expect(screen.getByRole('alert')).toBeVisible()
  expect(window.location.search).toBe('')
})

test('clicking a category opens its transactions, and filters can be cleared', async () => {
  openPage('/overview')
  await userEvent.click(await screen.findByRole('link', { name: /Food/ }))
  expect(window.location.pathname + window.location.search).toBe('/transactions?category=food')
  expect(screen.getByText('Zomato')).toBeVisible()
  expect(screen.queryByText('Employer')).toBeNull()

  await userEvent.type(screen.getByLabelText('Search transactions'), 'nothing like this')
  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(screen.getByText('Employer')).toBeVisible()
  expect(screen.getByText('+₹50.00')).toBeVisible()
})

test('a failed load can be retried', async () => {
  replies['/api/dashboard'] = { status: 500, body: {} }
  openPage('/overview')
  const retry = await screen.findByRole('button', { name: 'Try again' })
  replies['/api/dashboard'] = { body: DASHBOARD }
  await userEvent.click(retry)
  expect(await screen.findByText('Total spent')).toBeVisible()
})

const categoryRequests = () => requests.filter((url) => url.endsWith('/category'))

test('a category is only saved after pressing Save changes', async () => {
  replies['/api/transactions/1/category'] = { body: { status: 'ok', category: 'travel', is_manual: true } }
  openPage('/transactions')
  const select = await screen.findByLabelText('Category for Zomato')
  const save = screen.getByRole('button', { name: 'Save changes' })
  expect(screen.queryByLabelText('Category for Employer')).toBeNull() // only withdrawals can be changed
  expect(save).toBeDisabled()

  await userEvent.selectOptions(select, 'travel')
  expect(select).toHaveClass('is-draft')
  expect(screen.getByText('1 unsaved change')).toBeVisible()
  expect(categoryRequests()).toEqual([])

  await userEvent.click(save)
  await waitFor(() => expect(select).toHaveClass('is-manual'))
  expect(select).toHaveValue('travel')
  expect(categoryRequests()).toEqual(['/api/transactions/1/category'])
  expect(save).toBeDisabled()
})

test('unsaved categories can be undone, and survive visiting another page', async () => {
  openPage('/transactions')
  await userEvent.selectOptions(await screen.findByLabelText('Category for Zomato'), 'travel')
  await userEvent.click(screen.getByRole('link', { name: 'Statements' }))
  await userEvent.click(screen.getByRole('link', { name: 'Transactions' }))
  const select = screen.getByLabelText('Category for Zomato')
  expect(select).toHaveValue('travel')

  await userEvent.selectOptions(select, 'food') // back to the saved one
  expect(select).not.toHaveClass('is-draft')

  await userEvent.selectOptions(select, 'travel')
  await userEvent.click(screen.getByRole('button', { name: 'Discard' }))
  expect(select).toHaveValue('food')
  expect(categoryRequests()).toEqual([])
})

test('a category that fails to save stays selected, so it can be tried again', async () => {
  replies['/api/transactions/1/category'] = { status: 400, body: { detail: 'Unknown category' } }
  openPage('/transactions')
  const select = await screen.findByLabelText('Category for Zomato')
  await userEvent.selectOptions(select, 'travel')
  await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
  expect(await screen.findByText('1 change not saved. Unknown category')).toBeVisible()
  expect(select).toHaveValue('travel')
  expect(select).toHaveClass('is-draft')
  expect(screen.getByRole('button', { name: 'Save changes' })).toBeEnabled()
})

test('a rejected upload shows the reason', async () => {
  class FakeXhr {
    upload = {}
    status = 400
    response = { detail: 'Could not read .xlsx file' }
    onload = () => {}
    open() {}
    send() {
      setTimeout(() => this.onload())
    }
  }
  vi.stubGlobal('XMLHttpRequest', FakeXhr)
  openPage('/statements')
  await userEvent.upload(await screen.findByLabelText('Import bank statement'), new File(['x'], 'bad.xlsx'))
  expect(await screen.findByText('Could not read .xlsx file')).toBeVisible()
  expect(screen.getByLabelText('Import bank statement')).toBeEnabled()
})

const CATEGORIES = [
  { id: 1, name: 'food', keywords: ['zomato'], type: 'spending' },
  { id: 2, name: 'personal-care', keywords: ['salon'], type: 'spending' },
]

async function openCategories() {
  replies['GET /api/categories'] = { body: CATEGORIES }
  replies['PUT /api/categories'] = { body: { categories: CATEGORIES, updated: 9 } }
  openPage('/categories')
  return screen.findByRole('button', { name: /^Food/ })
}

const saveButton = () => screen.getByRole('button', { name: 'Save changes' })

test('categories can be added, renamed, reordered and given keywords', async () => {
  await userEvent.click(await openCategories())
  expect(saveButton()).toBeDisabled()
  await userEvent.click(screen.getByRole('button', { name: 'Remove zomato' }))
  await userEvent.type(screen.getByLabelText('Keywords'), 'dinner')
  expect(screen.getByText('Matches 1 payment')).toBeVisible()
  await userEvent.keyboard('{Enter}')
  await userEvent.clear(screen.getByLabelText('Name'))
  await userEvent.type(screen.getByLabelText('Name'), 'Eating out')
  await userEvent.click(screen.getByRole('button', { name: 'Move Eating out down' }))

  await userEvent.click(screen.getByRole('button', { name: 'Add category' }))
  expect(screen.getByLabelText('Name')).toHaveFocus()
  await userEvent.type(screen.getByLabelText('Name'), 'Hobby')
  await userEvent.click(screen.getByRole('button', { name: 'Investment' }))
  expect(saved).toBeUndefined()

  await userEvent.click(saveButton())
  expect(await screen.findByText('Categories saved. 9 payments changed category.')).toBeVisible()
  expect(saved).toEqual({
    categories: [
      { id: null, name: 'Hobby', keywords: [], type: 'investment' },
      { id: 2, name: 'personal-care', keywords: ['salon'], type: 'spending' }, // shown as "Personal care", saved unchanged
      { id: 1, name: 'Eating out', keywords: ['dinner'], type: 'spending' },
    ],
    deleted: [],
  })
  expect(requests.filter((url) => url === '/api/dashboard')).toHaveLength(2) // totals are loaded again
})

test('deleting a used category asks where its payments go', async () => {
  await userEvent.click(await openCategories())
  await userEvent.click(screen.getByRole('button', { name: 'Delete category' }))
  await userEvent.selectOptions(screen.getByLabelText('Move its 1 payment to'), 'Personal care')
  await userEvent.click(screen.getByRole('button', { name: 'Delete category' }))
  expect(screen.queryByRole('button', { name: /^Food/ })).toBeNull()

  // The target gets a new name before saving
  await userEvent.click(screen.getByRole('button', { name: /^Personal care/ }))
  await userEvent.type(screen.getByLabelText('Name'), '!')
  await userEvent.click(saveButton())
  await waitFor(() => expect(saved?.deleted).toEqual([{ id: 1, move_to: 'Personal care!' }]))
})

test('category edits survive other pages, a failed save and can be discarded', async () => {
  await userEvent.click(await openCategories())
  await userEvent.click(screen.getByRole('button', { name: 'Remove zomato' }))
  await userEvent.click(screen.getByRole('link', { name: 'Statements' }))
  await userEvent.click(screen.getByRole('link', { name: 'Categories' }))
  expect(screen.getByRole('button', { name: /^Food\s*0 keywords/ })).toBeVisible()

  replies['PUT /api/categories'] = { status: 400, body: { detail: 'Every category needs a name.' } }
  await userEvent.click(saveButton())
  expect(await screen.findByText('Every category needs a name.')).toBeVisible()
  expect(saveButton()).toBeEnabled()

  await userEvent.click(screen.getByRole('button', { name: 'Discard' }))
  expect(screen.getByRole('button', { name: /^Food\s*1 keyword/ })).toBeVisible()
  expect(saveButton()).toBeDisabled()
})

test('unsaved choices for a removed category are dropped', async () => {
  replies['GET /api/categories'] = { body: CATEGORIES }
  replies['PUT /api/categories'] = { body: { categories: CATEGORIES, updated: 9 } }
  openPage('/transactions')
  await userEvent.selectOptions(await screen.findByLabelText('Category for Zomato'), 'travel')
  await userEvent.click(screen.getByRole('link', { name: 'Categories' }))
  await userEvent.click(await screen.findByRole('button', { name: 'Move Food down' }))
  await userEvent.click(saveButton()) // the saved list has no "travel"
  await screen.findByText(/Categories saved/)
  await userEvent.click(screen.getByRole('link', { name: 'Transactions' }))
  expect(await screen.findByLabelText('Category for Zomato')).toHaveValue('food')
})

test.each([
  [0, 'No payments changed category.'],
  [1, '1 payment changed category.'],
])('Update categories says how many payments changed (%i)', async (updated, message) => {
  replies['/api/refresh-categories'] = { body: { status: 'ok', updated } }
  openPage('/transactions')
  await userEvent.click(await screen.findByRole('button', { name: 'Update categories' }))
  expect(await screen.findByText(message)).toBeVisible()
})

test('the overview shows the biggest categories and opens the rest on request', async () => {
  const transactions = Array.from({ length: 9 }, (_, i) => ({
    ...DASHBOARD.transactions[0], id: i + 1, category: `group ${i + 1}`, withdrawn: 900 - i * 100,
  }))
  replies['/api/dashboard'] = { body: { ...DASHBOARD, transactions } }
  openPage('/overview')
  const more = await screen.findByRole('button', { name: /3 more categories.*₹600/ })
  expect(screen.queryByRole('link', { name: /Group 9/ })).toBeNull()
  await userEvent.click(more)
  expect(screen.getByRole('link', { name: /Group 9/ })).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Show less' }))
  expect(screen.queryByRole('link', { name: /Group 9/ })).toBeNull()
})

const [PAYMENT, DEPOSIT] = DASHBOARD.transactions
const WITH_INVESTMENTS: Dashboard = {
  ...DASHBOARD,
  category_options: ['food', 'Stocks'],
  investment_categories: ['Stocks'],
  transactions: [
    PAYMENT,
    { ...PAYMENT, id: 3, beneficiary: 'Broker', category: 'Stocks', withdrawn: 5000 },
    DEPOSIT,
    { ...DEPOSIT, id: 4, beneficiary: 'Fund house', category: 'Stocks', is_manual: true, deposited: 900 },
  ],
}

test('the overview shows investments apart from spending and money in', async () => {
  replies['/api/dashboard'] = { body: WITH_INVESTMENTS }
  openPage('/overview')
  const figure = async (label: string) => (await screen.findByText(label)).parentElement
  expect(await figure('Total spent')).toHaveTextContent('₹100')
  expect(await figure('Money in')).toHaveTextContent('₹50')
  expect(await figure('Invested')).toHaveTextContent('₹5,000₹900 returned')
  expect(await figure('Paid the most to')).toHaveTextContent('Zomato')
  expect(screen.queryByRole('link', { name: /Stocks/ })).toBeNull()

  await userEvent.click(screen.getByRole('link', { name: '₹5,000' }))
  expect(window.location.search).toBe('?type=invested')
  expect(screen.getByText('Broker')).toBeVisible()
  expect(screen.getByText('Fund house')).toBeVisible()
  expect(screen.queryByText('Zomato')).toBeNull()
  expect(screen.getAllByText('Investment')).toHaveLength(2)
})

test('longer periods show the average per month, with the daily one below', async () => {
  const transactions = [PAYMENT, { ...PAYMENT, id: 5, date: '2026-01-01', withdrawn: 900 }] // 1,000 in 100 days
  replies['/api/dashboard'] = { body: { ...DASHBOARD, transactions } }
  openPage('/overview')
  expect((await screen.findByText('Average per month')).parentElement).toHaveTextContent('₹304₹10 per day')

  cleanup()
  openPage('/overview?start_date=2026-04-01&end_date=2026-04-30')
  expect(await screen.findByText('Average per day')).toBeVisible()
  expect(screen.queryByText('Average per month')).toBeNull()
})

test('money received can be marked as an investment coming back', async () => {
  replies['/api/dashboard'] = { body: WITH_INVESTMENTS }
  replies['/api/transactions/2/category'] = { body: { status: 'ok', category: 'Stocks', is_manual: true } }
  openPage('/transactions')
  expect(await screen.findByText(/₹100 spent · ₹50 received · ₹5,000 invested · ₹900 returned/)).toBeVisible()
  const select = screen.getByLabelText('Type of money from Employer')
  expect(select).toHaveDisplayValue('Money in')
  await userEvent.selectOptions(select, 'Stocks')
  await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
  expect(await screen.findByText(/₹100 spent · ₹5,000 invested · ₹950 returned/)).toBeVisible()
})

test('the left pane collapses with its button or Ctrl + B, and stays that way', async () => {
  localStorage.removeItem('spendly-sidebar')
  openPage('/overview')
  const toggle = await screen.findByRole('button', { name: 'Side menu' })
  expect(toggle).toHaveAttribute('aria-expanded', 'true')

  await userEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(localStorage.getItem('spendly-sidebar')).toBe('collapsed')
  expect(screen.getByRole('link', { name: 'Transactions' })).toBeInTheDocument()

  cleanup()
  openPage('/overview')
  expect(await screen.findByRole('button', { name: 'Side menu' })).toHaveAttribute('aria-expanded', 'false')
  await userEvent.keyboard('{Control>}b{/Control}')
  expect(screen.getByRole('button', { name: 'Side menu' })).toHaveAttribute('aria-expanded', 'true')
})
