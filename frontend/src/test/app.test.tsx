import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import type { Dashboard } from '../api/types'
import App from '../App'

// jsdom has no canvas, so the charts are replaced with nothing
vi.mock('react-chartjs-2', () => ({ Doughnut: () => null, Bar: () => null }))

const USER = { name: 'Test User', email: 'test@example.com', initials: 'TU' }

const DASHBOARD: Dashboard = {
  stats: { total_spent: '₹100.00', transaction_count: 2, top_category: 'food' },
  transactions: [
    { id: 1, date: '2026-04-10', beneficiary: 'Zomato', txn_note: 'dinner', category: 'food', is_editable: true, is_manual: false, amount: '₹100.00' },
    { id: 2, date: '2026-04-09', beneficiary: 'Employer', txn_note: 'refund', category: 'Uncategorised', is_editable: false, is_manual: false, amount: '₹0.00' },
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
  expect(await screen.findByText('Transaction History')).toBeVisible()
  expect(window.location.pathname).toBe('/profile')
})

test('an expired session returns to the login page', async () => {
  replies['/api/dashboard'] = { status: 401, body: { detail: 'Please sign in.' } }
  openPage('/profile')
  expect(await screen.findByText('Welcome back')).toBeVisible()
})

test('the date filter is kept in the URL and can be cleared', async () => {
  openPage('/profile?start_date=2026-04-01')
  expect(await screen.findByLabelText('From')).toHaveValue('2026-04-01')
  await userEvent.type(screen.getByLabelText('To'), '2026-04-30')
  await userEvent.click(screen.getByRole('button', { name: 'Apply' }))
  expect(window.location.search).toBe('?start_date=2026-04-01&end_date=2026-04-30')
  await waitFor(() => expect(requests.at(-1)).toBe('/api/dashboard?start_date=2026-04-01&end_date=2026-04-30'))

  await userEvent.click(screen.getByRole('link', { name: 'Clear' }))
  expect(window.location.search).toBe('')
  expect(screen.getByLabelText('From')).toHaveValue('')
})

test('a saved category is marked as manual; only withdrawals can be changed', async () => {
  replies['/api/transactions/1/category'] = { body: { status: 'ok', category: 'travel', is_manual: true } }
  openPage('/profile')
  const select = await screen.findByLabelText('Category for Zomato')
  expect(screen.queryByLabelText('Category for Employer')).toBeNull()

  // What the server returns from now on
  const [first, second] = DASHBOARD.transactions
  replies['/api/dashboard'] = {
    body: { ...DASHBOARD, transactions: [{ ...first, category: 'travel', is_manual: true }, second] },
  }
  await userEvent.selectOptions(select, 'travel')
  await waitFor(() => expect(select).toHaveClass('is-manual'))
  expect(select).toHaveValue('travel')
})

test('a category that fails to save goes back to the old one', async () => {
  replies['/api/transactions/1/category'] = { status: 400, body: { detail: 'Unknown category' } }
  openPage('/profile')
  const select = await screen.findByLabelText('Category for Zomato')
  await userEvent.selectOptions(select, 'travel')
  expect(await screen.findByText('Unknown category')).toBeVisible()
  expect(select).toHaveValue('food')
  expect(select).toBeEnabled()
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
  openPage('/profile')
  await userEvent.upload(await screen.findByLabelText('Import Bank Statement'), new File(['x'], 'bad.xlsx'))
  await userEvent.click(screen.getByRole('button', { name: 'Upload' }))
  expect(await screen.findByText('Could not read .xlsx file')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Upload' })).toBeEnabled()
})
