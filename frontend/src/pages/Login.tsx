import { Eye, EyeOff } from 'lucide-react'
import { useState, type SubmitEvent } from 'react'
import { Navigate } from 'react-router'
import { errorMessage } from '../api/client'
import Brand from '../components/Brand'
import { useAuth } from '../context/auth'

export default function Login() {
  const { user, signIn } = useAuth()
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  if (user === undefined) return null
  if (user) return <Navigate to="/overview" replace />

  async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setSubmitting(true)
    setError('')
    try {
      await signIn(String(form.get('email')), String(form.get('password')))
    } catch (err) {
      setError(errorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <main className="login">
      <title>Sign in — Spendly</title>
      <Brand />
      <div className="login-box">
        <h1>Welcome back</h1>
        <p>Sign in to see where your money goes.</p>
        <form onSubmit={handleSubmit}>
          <label htmlFor="email">Email address</label>
          <input className="input" type="email" id="email" name="email" autoComplete="username" required autoFocus />
          <label htmlFor="password">Password</label>
          <div className="password">
            <input
              className="input"
              type={showPassword ? 'text' : 'password'}
              id="password"
              name="password"
              autoComplete="current-password"
              required
            />
            <button
              type="button"
              aria-label={showPassword ? 'Hide characters' : 'Show characters'}
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
            </button>
          </div>
          {error && (
            <p className="field-error" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="btn btn--primary btn--large" disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </div>
    </main>
  )
}
