import { useEffect } from 'react'
import { Link, Outlet, useLocation } from 'react-router'
import { errorMessage } from '../api/client'
import { useAuth } from '../context/auth'
import { useToast } from '../context/toast'

function NavLinks() {
  const { user, signOut } = useAuth()
  const showToast = useToast()

  if (user === undefined) return null
  if (user === null) return <Link to="/login">Sign in</Link>
  return (
    <>
      <Link to="/profile">{user.name.split(' ')[0]}</Link>
      <a
        href="/"
        className="nav-cta"
        onClick={(e) => {
          e.preventDefault()
          signOut().catch((error) => showToast(errorMessage(error), 'error'))
        }}
      >
        Sign out
      </a>
    </>
  )
}

export default function Layout() {
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname])

  return (
    <>
      <nav className="navbar">
        <div className="nav-inner">
          <Link to="/" className="nav-brand">
            <span className="brand-icon">◈</span>
            <span className="brand-name">Spendly</span>
          </Link>
          <div className="nav-links">
            <NavLinks />
          </div>
        </div>
      </nav>

      <main className="main-content">
        <Outlet />
      </main>

      <footer className="footer">
        <div className="footer-inner">
          <span className="brand-icon">◈</span>
          <span className="footer-name">Spendly</span>
          <p className="footer-copy">Track every rupee. Own your finances.</p>
          <Link to="/terms">Terms and Conditions</Link>
          <Link to="/privacy">Privacy Policy</Link>
        </div>
      </footer>
    </>
  )
}
