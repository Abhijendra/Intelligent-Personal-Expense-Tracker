import { ArcElement, Chart, DoughnutController, Tooltip, type ChartOptions } from 'chart.js'
import { Doughnut } from 'react-chartjs-2'
import type { CategoryTotal } from '../../api/types'
import { categoryColor, formatRupees } from './chartTheme'

Chart.register(ArcElement, DoughnutController, Tooltip)

const OPTIONS: ChartOptions<'doughnut'> = {
  cutout: '62%',
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: { callbacks: { label: (ctx) => ` ${ctx.label}: ${formatRupees(ctx.parsed)}` } },
  },
}

export default function CategoryChart({ categories }: { categories: CategoryTotal[] }) {
  const colors = categories.map((c, i) => categoryColor(i, c.is_misc))
  const chartData = {
    labels: categories.map((c) => c.name),
    datasets: [
      { data: categories.map((c) => c.value), backgroundColor: colors, borderWidth: 2, borderColor: '#fff' },
    ],
  }

  return (
    <div className="profile-card">
      <div className="profile-card-header">
        <div className="profile-section-title">Spending by Category</div>
      </div>
      {categories.length > 0 ? (
        <>
          <div className="chart-wrap">
            <Doughnut data={chartData} options={OPTIONS} aria-label="Spending by category" />
          </div>
          <ul className="category-legend">
            {categories.map((c, i) => (
              <li className="legend-row" key={c.name}>
                <span className="legend-swatch" style={{ background: colors[i] }}></span>
                <span className="legend-name">{c.name}</span>
                <span className="legend-pct">{c.pct}%</span>
                <span className="legend-amt">{c.amount}</span>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="txn-empty">No spending to chart yet.</p>
      )}
    </div>
  )
}
