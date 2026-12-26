import { useCallback, useEffect, useState } from 'react'
import { errorMessage, getDashboard } from '../api/client'
import type { CategoryResult, Dashboard } from '../api/types'
import { useToast } from '../context/toast'

/** Loads all transactions and uploads once; the pages filter them in the browser. */
export function useDashboard() {
  const showToast = useToast()
  const [data, setData] = useState<Dashboard | null>(null)
  const [failed, setFailed] = useState(false)
  const [version, setVersion] = useState(0) // bumped to load again

  useEffect(() => {
    const controller = new AbortController()
    getDashboard(controller.signal)
      .then((dashboard) => {
        if (controller.signal.aborted) return
        setData(dashboard)
        setFailed(false)
      })
      .catch((error) => {
        if (controller.signal.aborted) return
        showToast(errorMessage(error), 'error')
        setFailed(true)
      })
    return () => controller.abort()
  }, [version, showToast])

  const reload = useCallback(() => {
    setFailed(false)
    setVersion((v) => v + 1)
  }, [])

  /** Shows a saved category straight away; every total updates with it. */
  const applyCategory = useCallback((id: number, { category, is_manual }: CategoryResult) => {
    setData(
      (current) =>
        current && {
          ...current,
          transactions: current.transactions.map((t) => (t.id === id ? { ...t, category, is_manual } : t)),
        },
    )
  }, [])

  return { data, failed, reload, applyCategory }
}
