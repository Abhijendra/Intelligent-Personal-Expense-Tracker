import { useSearchParams } from 'react-router'
import type { Range } from '../lib/dates'

/** The chosen period lives in the URL, so refresh, back and bookmarks keep it. */
export function usePeriod() {
  const [params, setParams] = useSearchParams()
  const range: Range = { start: params.get('start_date') ?? '', end: params.get('end_date') ?? '' }

  function setRange(next: Range) {
    setParams((current) => withRange(current, next))
  }

  return { range, setRange }
}

export function withRange(current: URLSearchParams, { start, end }: Range): URLSearchParams {
  const next = new URLSearchParams(current)
  next.delete('start_date')
  next.delete('end_date')
  if (start) next.set('start_date', start)
  if (end) next.set('end_date', end)
  return next
}

/** A link to `path` that keeps the period and adds other filters. */
export function linkTo(path: string, range: Range, filters: Record<string, string> = {}): string {
  const query = withRange(new URLSearchParams(filters), range).toString()
  return query ? `${path}?${query}` : path
}
