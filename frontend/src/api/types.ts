// Shapes of the JSON sent by the API.
// These mirror app/api/schemas.py: change both together.

export interface User {
  name: string
  email: string
  initials: string
}

export interface Stats {
  total_spent: string
  transaction_count: number
  top_category: string
}

export interface Transaction {
  id: number
  date: string
  beneficiary: string
  txn_note: string
  category: string
  is_editable: boolean
  is_manual: boolean
  amount: string
  withdrawn: number
  deposited: number
}

export interface CategoryTotal {
  name: string
  amount: string
  value: number
  pct: number
  is_misc: boolean
}

export interface MonthTotal {
  month: string
  value: number
}

export interface Upload {
  id: number
  filename: string
  uploaded_at: string
  rows_inserted: number
  rows_skipped: number
}

export interface Dashboard {
  stats: Stats
  transactions: Transaction[]
  categories: CategoryTotal[]
  monthly: MonthTotal[]
  category_options: string[]
  uploads: Upload[]
}

export interface UploadResult {
  message: string
  inserted: number
  skipped: number
}

export interface CategoryResult {
  status: string
  category: string
  is_manual: boolean
}
