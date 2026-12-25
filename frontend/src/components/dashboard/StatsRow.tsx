import type { Stats } from '../../api/types'

export default function StatsRow({ stats }: { stats: Stats }) {
  const cards = [
    { label: 'Total Spent', value: stats.total_spent },
    { label: 'Transactions', value: stats.transaction_count },
    { label: 'Top Category', value: stats.top_category },
  ]
  return (
    <div className="stats-row">
      {cards.map((card) => (
        <div className="stat-card" key={card.label}>
          <div className="stat-value">{card.value}</div>
          <div className="stat-label">{card.label}</div>
        </div>
      ))}
    </div>
  )
}
