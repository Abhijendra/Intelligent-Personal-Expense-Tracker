import { ChevronsUpDown, LogOut, Monitor, Moon, Sun } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'
import { errorMessage } from '../api/client'
import { useAuth } from '../context/auth'
import { useToast } from '../context/toast'
import { useDismiss } from '../hooks/useDismiss'
import { useTheme, type Theme } from '../hooks/useTheme'

const THEMES: { value: Theme; label: string; Icon: typeof Sun }[] = [
  { value: 'system', label: 'System', Icon: Monitor },
  { value: 'light', label: 'Light', Icon: Sun },
  { value: 'dark', label: 'Dark', Icon: Moon },
]

export default function AccountMenu() {
  const { user, signOut } = useAuth()
  const { theme, setTheme } = useTheme()
  const showToast = useToast()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useDismiss(
    ref,
    open,
    useCallback(() => setOpen(false), []),
  )
  if (!user) return null

  return (
    <div className="account" ref={ref} data-tip={user.name}>
      <button
        type="button"
        className="account-button"
        aria-label={`Account: ${user.name}`}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <span className="avatar">{user.initials.slice(0, 2)}</span>
        <span className="account-name">{user.name}</span>
        <ChevronsUpDown size={16} aria-hidden />
      </button>
      {open && (
        <div className="popover account-popover">
          <div className="account-details">
            <strong>{user.name}</strong>
            <span>{user.email}</span>
          </div>
          <div className="segmented" role="group" aria-label="Theme">
            {THEMES.map(({ value, label, Icon }) => (
              <button key={value} type="button" aria-pressed={theme === value} onClick={() => setTheme(value)}>
                <Icon size={15} aria-hidden />
                {label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="menu-item"
            onClick={() => signOut().catch((error) => showToast(errorMessage(error), 'error'))}
          >
            <LogOut size={16} aria-hidden />
            Sign out
          </button>
        </div>
      )}
    </div>
  )
}
