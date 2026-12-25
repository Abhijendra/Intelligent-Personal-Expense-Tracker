import { Link } from 'react-router'
import { linkTo } from '../../hooks/usePeriod'
import type { Range } from '../../lib/dates'
import { categoryLabel, formatMoney, plural } from '../../lib/format'
import type { Group } from '../../lib/insights'
import CategoryIcon from './CategoryIcon'

const percent = (share: number) => (share < 0.01 ? '<1%' : `${Math.round(share * 100)}%`)

/** Categories ranked by spending. Each row opens its transactions. */
export default function CategoryList({ categories, range }: { categories: Group[]; range: Range }) {
  const largest = Math.max(...categories.map((c) => c.total))
  return (
    <ul className="categories">
      {categories.map((c) => (
        <li key={c.name}>
          <Link className="category" to={linkTo('/transactions', range, { category: c.name })}>
            <CategoryIcon name={c.name} />
            <span className="category-name">
              {categoryLabel(c.name)}
              <small>{plural(c.count, 'payment')}</small>
            </span>
            <span className="category-total">
              {formatMoney(c.total)}
              <small>{percent(c.share)}</small>
            </span>
            <span className="category-track" aria-hidden>
              <span style={{ width: `${(c.total / largest) * 100}%` }} />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
