import { formatMoney, formatMoneyShort } from '../../lib/format'
import { niceMax, type Bucket } from '../../lib/insights'

interface Props {
  unit: 'day' | 'month'
  buckets: Bucket[]
  onSelect: (bucket: Bucket) => void
}

/** Spending over time. Every bar is a button that opens that month or day. */
export default function SpendChart({ unit, buckets, onSelect }: Props) {
  const max = niceMax(Math.max(...buckets.map((b) => b.value)))
  // Few enough labels to fit on a phone: one a week, or about eight months
  const labelEvery = unit === 'day' && buckets.length > 7 ? 7 : Math.ceil(buckets.length / 8)

  return (
    <div className="chart" role="group" aria-label={`Spending by ${unit}`}>
      <div className="chart-axis" aria-hidden>
        <span>{formatMoneyShort(max)}</span>
        <span>{formatMoneyShort(max / 2)}</span>
        <span>₹0</span>
      </div>
      <div className="chart-bars">
        {buckets.map((b, i) => (
          <button
            key={b.range.start}
            type="button"
            className="bar"
            aria-label={`${b.title}: ${formatMoney(b.value)}`}
            onClick={() => onSelect(b)}
          >
            <span className="bar-track">
              <span className="bar-fill" style={{ height: `${(b.value / max) * 100}%` }}>
                <span className={`tooltip${i > buckets.length / 2 ? ' tooltip--left' : ''}`} aria-hidden>
                  <strong>{formatMoney(b.value)}</strong>
                  {b.title}
                </span>
              </span>
            </span>
            <span className="bar-label" aria-hidden>
              {i % labelEvery === 0 && b.label}
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}
