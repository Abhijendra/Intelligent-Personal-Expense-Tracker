import { useState } from 'react'

export type Theme = 'system' | 'light' | 'dark'
const KEY = 'spendly-theme' // also read by the script in index.html, before the page is drawn

export function useTheme() {
  const [theme, setThemeState] = useState<Theme>(() => (localStorage.getItem(KEY) as Theme | null) ?? 'system')

  function setTheme(next: Theme) {
    setThemeState(next)
    if (next === 'system') {
      localStorage.removeItem(KEY)
      delete document.documentElement.dataset.theme
    } else {
      localStorage.setItem(KEY, next)
      document.documentElement.dataset.theme = next
    }
  }

  return { theme, setTheme }
}
