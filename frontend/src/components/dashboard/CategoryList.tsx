import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { linkTo } from '../../hooks/usePeriod'
import type { Range } from '../../lib/dates'
import { categoryLabel, formatMoney, plural } from '../../lib/format'
import { splitCategories, type Group } from '../../lib/insights'
import { categoryTone, toneClass } from '../../lib/tones'
import CategoryIcon from './CategoryIcon'

const percent = (share: number) => (share < 0.01 ? '<1%' : `${Math.round(share * 100)}%`)

/** The biggest categories, and a last row that opens the rest. Each category opens its transactions. */
export default function CategoryList({ categories, range }: { categories: Group[]; range: Range }) {
  const [open, setOpen] = useState(false)
  const { top, rest } = splitCategories(categories)
  const largest = Math.max(...categories.map((c) => c.total))
  const restTotal = rest.reduce((total, c) => total + c.total, 0)
  const restShare = rest.reduce((total, c) => total + c.share, 0)

  return (
    <ul className="categories">
      {(open ? categories : top).map((c) => (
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
            <span className={`category-track ${toneClass(categoryTone(c.name))}`} aria-hidden>
              <span style={{ width: `${(c.total / largest) * 100}%` }} />
            </span>
          </Link>
        </li>
      ))}
      {rest.length > 0 && (
        <li key="more">
          <button type="button" className="category category-more" aria-expanded={open} onClick={() => setOpen(!open)}>
            <span className="category-icon" aria-hidden>
              <ChevronDown size={18} strokeWidth={1.75} />
            </span>
            <span className="category-name">
              {open ? 'Show less' : `${rest.length} more categories`}
              {!open && <small>Show all</small>}
            </span>
            {!open && (
              <span className="category-total">
                {formatMoney(restTotal)}
                <small>{percent(restShare)}</small>
              </span>
            )}
          </button>
        </li>
      )}
    </ul>
  )
}
