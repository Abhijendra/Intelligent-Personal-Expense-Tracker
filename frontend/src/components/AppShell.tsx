import { FileUp, LayoutDashboard, PanelLeftClose, PanelLeftOpen, ReceiptText, Tags } from 'lucide-react'
import { useEffect } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import type { Shell } from '../context/shell'
import { useCategoryDrafts } from '../hooks/useCategoryDrafts'
import { useCategoryEditor } from '../hooks/useCategoryEditor'
import { useDashboard } from '../hooks/useDashboard'
import { linkTo, usePeriod } from '../hooks/usePeriod'
import { useSidebar } from '../hooks/useSidebar'
import AccountMenu from './AccountMenu'
import Brand from './Brand'

const PAGES = [
  { path: '/overview', label: 'Overview', Icon: LayoutDashboard },
  { path: '/transactions', label: 'Transactions', Icon: ReceiptText },
  { path: '/categories', label: 'Categories', Icon: Tags },
  { path: '/statements', label: 'Statements', Icon: FileUp },
]

function Skeleton() {
  return (
    <div className="page" role="status" aria-label="Loading">
      <div className="skeleton skeleton--title" />
      <div className="skeleton skeleton--hero" />
      <div className="tiles">
        <div className="skeleton skeleton--tile" />
        <div className="skeleton skeleton--tile" />
        <div className="skeleton skeleton--tile" />
        <div className="skeleton skeleton--tile" />
      </div>
    </div>
  )
}

/** The frame around every signed-in page: sidebar on wide screens, tab bar on phones. */
export default function AppShell() {
  const { pathname } = useLocation()
  const { range } = usePeriod()
  const { collapsed, toggle } = useSidebar()
  const { data, failed, reload, applyCategory } = useDashboard()
  // Unsaved changes are kept here, not on their pages, so visiting another page doesn't lose them
  const categoryDrafts = useCategoryDrafts(applyCategory)
  const categoryEditor = useCategoryEditor((names) => {
    categoryDrafts.keepDraftsFor(names)
    reload()
  })

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname])

  return (
    <div className={`shell${collapsed ? ' is-collapsed' : ''}`}>
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <header className="sidebar">
        <Brand to="/overview" />
        <button
          type="button"
          className="sidebar-toggle"
          aria-label="Side menu"
          aria-expanded={!collapsed}
          aria-keyshortcuts="Control+B Meta+B"
          data-tip={`${collapsed ? 'Expand' : 'Collapse'} (Ctrl + B)`}
          onClick={toggle}
        >
          {collapsed ? <PanelLeftOpen size={18} aria-hidden /> : <PanelLeftClose size={18} aria-hidden />}
        </button>
        <nav className="nav" aria-label="Main">
          {PAGES.map(({ path, label, Icon }) => (
            <NavLink key={path} to={linkTo(path, range)} className="nav-item" data-tip={label}>
              <Icon size={18} aria-hidden />
              <span className="nav-label">{label}</span>
            </NavLink>
          ))}
        </nav>
        <AccountMenu />
      </header>

      <main id="content" className="content" tabIndex={-1}>
        {data ? (
          <Outlet context={{ data, reload, categoryDrafts, categoryEditor } satisfies Shell} />
        ) : failed ? (
          <div className="page empty">
            <h1>We couldn’t load your data</h1>
            <p>Check your connection, then try again.</p>
            <button type="button" className="btn btn--primary" onClick={reload}>
              Try again
            </button>
          </div>
        ) : (
          <Skeleton />
        )}
      </main>
    </div>
  )
}
