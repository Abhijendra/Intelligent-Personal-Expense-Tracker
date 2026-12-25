import type { SubmitEvent } from 'react'
import { Link } from 'react-router'

interface Props {
  startDate: string
  endDate: string
  onApply: (startDate: string, endDate: string) => void
}

export default function DateFilter({ startDate, endDate, onApply }: Props) {
  const active = Boolean(startDate || endDate)

  function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    onApply(String(form.get('start_date')), String(form.get('end_date')))
  }

  return (
    <div className="filter-bar">
      {/* The key resets the inputs when the URL changes, e.g. with the back button */}
      <form className="filter-form" key={`${startDate}|${endDate}`} onSubmit={handleSubmit}>
        <label className="filter-label" htmlFor="start_date">
          From
        </label>
        <input
          className="form-input filter-input"
          type="date"
          name="start_date"
          id="start_date"
          defaultValue={startDate}
        />
        <label className="filter-label" htmlFor="end_date">
          To
        </label>
        <input className="form-input filter-input" type="date" name="end_date" id="end_date" defaultValue={endDate} />
        <button className="btn-primary" type="submit">
          Apply
        </button>
        {active && (
          <Link className="filter-clear" to="/profile">
            Clear
          </Link>
        )}
      </form>
      {active && (
        <span className="filter-active-label">
          Showing {startDate || '…'} → {endDate || '…'}
        </span>
      )}
    </div>
  )
}
