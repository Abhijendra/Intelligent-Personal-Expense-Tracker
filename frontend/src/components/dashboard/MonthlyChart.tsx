import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip, type ChartOptions } from 'chart.js'
import { Bar } from 'react-chartjs-2'
import type { MonthTotal } from '../../api/types'
import { BAR_COLOR, formatRupees } from './chartTheme'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)

const OPTIONS: ChartOptions<'bar'> = {
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: { callbacks: { label: (ctx) => ` ${formatRupees(ctx.parsed.y)}` } },
  },
  scales: {
    x: { grid: { display: false } },
    y: { ticks: { callback: (value) => formatRupees(value) }, grid: { color: '#eeebe4' } },
  },
}

export default function MonthlyChart({ monthly }: { monthly: MonthTotal[] }) {
  const chartData = {
    labels: monthly.map((m) => m.month),
    datasets: [{ data: monthly.map((m) => m.value), backgroundColor: BAR_COLOR, borderRadius: 4 }],
  }

  return (
    <div className="profile-card">
      <div className="profile-card-header">
        <div className="profile-section-title">Monthly Spending</div>
      </div>
      {monthly.length > 0 ? (
        <div className="chart-wrap chart-wrap--bar">
          <Bar data={chartData} options={OPTIONS} aria-label="Monthly spending" />
        </div>
      ) : (
        <p className="txn-empty">No spending to chart yet.</p>
      )}
    </div>
  )
}
