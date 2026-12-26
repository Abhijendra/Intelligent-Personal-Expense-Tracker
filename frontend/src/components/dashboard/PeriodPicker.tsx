import { CalendarDays, Check, ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'
import { useCallback, useRef, useState, type SubmitEvent } from 'react'
import { useDismiss } from '../../hooks/useDismiss'
import { usePeriod } from '../../hooks/usePeriod'
import { isWholeMonth, monthRange, presets, rangeLabel, type Range } from '../../lib/dates'

export default function PeriodPicker() {
  const { range, setRange } = usePeriod()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const ref = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(ref, open, close)

  function choose(next: Range) {
    setRange(next)
    setError('')
    close()
  }

  function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const next = { start: String(form.get('start_date')), end: String(form.get('end_date')) }
    if (next.start && next.end && next.start > next.end) setError('“From” must be before “To”.')
    else choose(next)
  }

  return (
    <div className="period" ref={ref}>
      {isWholeMonth(range) && (
        <button
          type="button"
          className="btn btn--icon"
          aria-label="Previous month"
          onClick={() => choose(monthRange(range.start, -1))}
        >
          <ChevronLeft size={18} aria-hidden />
        </button>
      )}
      <button type="button" className="btn period-button" aria-expanded={open} onClick={() => setOpen(!open)}>
        <CalendarDays size={16} aria-hidden />
        <span className="visually-hidden">Period:</span>
        {rangeLabel(range)}
        <ChevronDown size={16} aria-hidden />
      </button>
      {isWholeMonth(range) && (
        <button
          type="button"
          className="btn btn--icon"
          aria-label="Next month"
          onClick={() => choose(monthRange(range.start, 1))}
        >
          <ChevronRight size={18} aria-hidden />
        </button>
      )}

      {open && (
        <div className="popover period-popover">
          {presets().map((preset) => {
            const selected = preset.range.start === range.start && preset.range.end === range.end
            return (
              <button
                key={preset.label}
                type="button"
                className="menu-item"
                aria-pressed={selected}
                onClick={() => choose(preset.range)}
              >
                {preset.label}
                {selected && <Check size={16} aria-hidden />}
              </button>
            )
          })}
          <form className="period-form" onSubmit={handleSubmit}>
            <label htmlFor="start_date">From</label>
            <input className="input" type="date" name="start_date" id="start_date" defaultValue={range.start} />
            <label htmlFor="end_date">To</label>
            <input className="input" type="date" name="end_date" id="end_date" defaultValue={range.end} />
            {error && (
              <p className="field-error" role="alert">
                {error}
              </p>
            )}
            <button type="submit" className="btn btn--primary">
              Apply dates
            </button>
          </form>
        </div>
      )}
    </div>
  )
}
