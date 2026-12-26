import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import type { Dashboard } from '../api/types'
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
  uploads: [],
}

type Reply = { status?: number; body: unknown }
let replies: Record<string, Reply>
let requests: string[]

beforeEach(() => {
  requests = []
  replies = { '/api/me': { body: USER }, '/api/dashboard': { body: DASHBOARD } }
  vi.stubGlobal('fetch', async (url: string) => {
    requests.push(url)
    const reply = replies[url.split('?')[0]] ?? { status: 404, body: {} }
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
