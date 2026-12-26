// Dates are "YYYY-MM-DD" text everywhere, so they can be compared with < and >.

export interface Range {
  start: string // '' means no limit
  end: string
}

export const isIsoDate = (text: string) => /^\d{4}-\d{2}-\d{2}$/.test(text)

// Noon avoids surprises on days when the clocks change
const toDate = (iso: string) => new Date(`${iso}T12:00:00`)

export function toIso(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export const today = () => toIso(new Date())

export function addDays(iso: string, days: number): string {
  const date = toDate(iso)
  date.setDate(date.getDate() + days)
  return toIso(date)
}

/** Number of days from start to end, counting both. */
export const countDays = (start: string, end: string) =>
  Math.round((toDate(end).getTime() - toDate(start).getTime()) / 86_400_000) + 1

export const inRange = (iso: string, { start, end }: Range) => (!start || iso >= start) && (!end || iso <= end)

/** The whole month that is `offset` months away from the month of `iso`. */
export function monthRange(iso: string, offset = 0): Range {
  const [year, month] = iso.split('-').map(Number)
  return {
    start: toIso(new Date(year, month - 1 + offset, 1, 12)),
    end: toIso(new Date(year, month + offset, 0, 12)),
  }
}

export function isWholeMonth({ start, end }: Range): boolean {
  if (!isIsoDate(start)) return false
  const month = monthRange(start)
  return month.start === start && month.end === end
}

/** The period just before this one, used for "vs previous". Null when the range is open-ended. */
export function previousRange(range: Range, now = today()): Range | null {
  if (!isIsoDate(range.start) || !isIsoDate(range.end) || range.start > range.end || range.start > now) return null
  if (isWholeMonth(range)) {
    const previous = monthRange(range.start, -1)
    if (range.end <= now) return previous
    // The month isn't over: compare with the same days of last month
    const sameDay = addDays(previous.start, countDays(range.start, now) - 1)
    return { start: previous.start, end: sameDay < previous.end ? sameDay : previous.end }
  }
  const end = range.end < now ? range.end : now
  return { start: addDays(range.start, -countDays(range.start, end)), end: addDays(range.start, -1) }
}

export function presets(now = today()): { label: string; range: Range }[] {
  return [
    { label: 'This month', range: monthRange(now) },
    { label: 'Last month', range: monthRange(now, -1) },
    { label: 'Last 3 months', range: { start: monthRange(now, -2).start, end: monthRange(now).end } },
    { label: 'This year', range: { start: `${now.slice(0, 4)}-01-01`, end: `${now.slice(0, 4)}-12-31` } },
    { label: 'All time', range: { start: '', end: '' } },
  ]
}

const format = (options: Intl.DateTimeFormatOptions) => {
  const formatter = new Intl.DateTimeFormat('en-IN', options)
  return (iso: string) => (isIsoDate(iso) ? formatter.format(toDate(iso)) : iso)
}

export const formatDate = format({ day: 'numeric', month: 'short', year: 'numeric' })
export const formatDay = format({ weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
export const formatDayShort = format({ day: 'numeric', month: 'short' })
export const formatMonth = format({ month: 'long', year: 'numeric' })
export const formatMonthShort = format({ month: 'short' })

export function rangeLabel(range: Range): string {
  const { start, end } = range
  if (!start && !end) return 'All time'
  if (isWholeMonth(range)) return formatMonth(start)
  if (start && start === end) return formatDate(start)
  if (!start) return `Until ${formatDate(end)}`
  if (!end) return `Since ${formatDate(start)}`
  const preset = presets().find((p) => p.range.start === start && p.range.end === end)
  if (preset) return preset.label
  if (start.slice(0, 7) === end.slice(0, 7)) return `${Number(start.slice(8))}–${formatDate(end)}`
  return `${formatDate(start)} – ${formatDate(end)}`
}
