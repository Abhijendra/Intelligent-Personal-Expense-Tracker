import { useSearchParams } from 'react-router'
import CategoryChart from '../components/dashboard/CategoryChart'
import DateFilter from '../components/dashboard/DateFilter'
import MonthlyChart from '../components/dashboard/MonthlyChart'
import StatsRow from '../components/dashboard/StatsRow'
import TransactionTable from '../components/dashboard/TransactionTable'
import UploadCard from '../components/dashboard/UploadCard'
import UploadHistory from '../components/dashboard/UploadHistory'
import { useDashboard } from '../hooks/useDashboard'

export default function Profile() {
  // The date filter lives in the URL, so refresh, back and shared links keep it
  const [params, setParams] = useSearchParams()
  const startDate = params.get('start_date') ?? ''
  const endDate = params.get('end_date') ?? ''
  const { data, loading, reload, applyCategory } = useDashboard(startDate, endDate)

  function applyFilter(start: string, end: string) {
    const next = new URLSearchParams()
    if (start) next.set('start_date', start)
    if (end) next.set('end_date', end)
    setParams(next)
  }

  return (
    <div className="dashboard-page">
      <title>Spendly</title>
      {data ? (
        <div className={`profile-section${loading ? ' is-refetching' : ''}`}>
          <StatsRow stats={data.stats} />
          <UploadCard onUploaded={reload} />
          <DateFilter startDate={startDate} endDate={endDate} onApply={applyFilter} />
          <div className="profile-layout">
            <TransactionTable
              transactions={data.transactions}
              categoryOptions={data.category_options}
              onCategorySaved={applyCategory}
              onRefreshed={reload}
            />
            <div className="chart-column">
              <CategoryChart categories={data.categories} />
              <MonthlyChart monthly={data.monthly} />
            </div>
          </div>
          <UploadHistory uploads={data.uploads} />
        </div>
      ) : (
        <div className="profile-section">
          <p className="txn-empty">{loading ? 'Loading…' : 'Could not load your dashboard. Please refresh the page.'}</p>
        </div>
      )}
    </div>
  )
}
