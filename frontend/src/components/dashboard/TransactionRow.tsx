import type { ReactNode } from 'react'
import type { Transaction } from '../../api/types'
import { formatMoneyExact, payeeName } from '../../lib/format'
import CategoryIcon from './CategoryIcon'

interface Props {
  transaction: Transaction
  detail: string // the smaller second line
  investment?: boolean
  children?: ReactNode // shown between the name and the amount
}

export default function TransactionRow({ transaction: t, detail, investment = false, children }: Props) {
  const received = t.withdrawn <= 0
  return (
    <li className="txn">
      <CategoryIcon name={t.category} plain={received} />
      <div className="txn-text">
        <span className="txn-name" title={t.beneficiary}>
          {payeeName(t.beneficiary)}
        </span>
        {(detail || investment) && (
          <span className="txn-detail">
            {investment && <span className="tag">Investment</span>}
            {detail}
          </span>
        )}
      </div>
      {children}
      <span className={`txn-amount${received ? ' is-received' : ''}`}>
        {received ? `+${formatMoneyExact(t.deposited)}` : formatMoneyExact(t.withdrawn)}
      </span>
    </li>
  )
}
