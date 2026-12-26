import { useEffect, useState } from 'react'

const KEY = 'spendly-sidebar'

/** Whether the left pane shows only icons. Remembered in this browser; Ctrl + B (or ⌘ + B) switches it. */
export function useSidebar() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(KEY) === 'collapsed')

  useEffect(() => {
    localStorage.setItem(KEY, collapsed ? 'collapsed' : 'open')
  }, [collapsed])

  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || e.key.toLowerCase() !== 'b') return
      e.preventDefault() // some browsers open their bookmarks with it
      if (!e.repeat) setCollapsed((current) => !current)
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [])

  return { collapsed, toggle: () => setCollapsed((current) => !current) }
}
