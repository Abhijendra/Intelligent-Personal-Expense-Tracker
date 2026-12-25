import { useCallback, useEffect, useState } from 'react'
import { errorMessage, getDashboard } from '../api/client'
import type { CategoryResult, Dashboard } from '../api/types'
import { useToast } from '../context/toast'

/** Loads the dashboard for a date range, and again whenever the range changes. */
export function useDashboard(startDate: string, endDate: string) {
  const showToast = useToast()
  const [data, setData] = useState<Dashboard | null>(null)
  const [version, setVersion] = useState(0) // bumped to load the same range again
  const requestKey = `${startDate}|${endDate}|${version}`
  const [finishedKey, setFinishedKey] = useState('') // the last request that was answered

  useEffect(() => {
    // Cancelling the previous request stops a slow, outdated answer replacing a newer one
    const controller = new AbortController()
    getDashboard(startDate, endDate, controller.signal)
      .then((dashboard) => {
        if (controller.signal.aborted) return
        setData(dashboard)
        setFinishedKey(requestKey)
      })
      .catch((error) => {
        if (controller.signal.aborted) return
        showToast(errorMessage(error), 'error')
        setFinishedKey(requestKey)
      })
    return () => controller.abort()
  }, [startDate, endDate, requestKey, showToast])

  const reload = useCallback(() => setVersion((v) => v + 1), [])

  /** Shows a saved category straight away, then reloads the totals and charts. */
  const applyCategory = useCallback(
    (id: number, { category, is_manual }: CategoryResult) => {
      setData(
        (current) =>
          current && {
            ...current,
            transactions: current.transactions.map((t) => (t.id === id ? { ...t, category, is_manual } : t)),
          },
      )
      reload()
    },
    [reload],
  )

  return { data, loading: finishedKey !== requestKey, reload, applyCategory }
}
