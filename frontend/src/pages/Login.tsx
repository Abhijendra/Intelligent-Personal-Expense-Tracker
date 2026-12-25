import { useState, type SubmitEvent } from 'react'
import { Navigate } from 'react-router'
import { errorMessage } from '../api/client'
import { useAuth } from '../context/auth'

export default function Login() {
  const { user, signIn } = useAuth()
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user === undefined) return null
  if (user) return <Navigate to="/profile" replace />

  async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setSubmitting(true)
    try {
      await signIn(String(form.get('email')), String(form.get('password')))
    } catch (err) {
      setError(errorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <section className="auth-section">
      <title>Sign in — Spendly</title>
      <div className="auth-container">
        <div className="auth-header">
          <h1 className="auth-title">Welcome back</h1>
          <p className="auth-subtitle">Sign in to your Spendly account</p>
        </div>

        <div className="auth-card">
          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="email">Email address</label>
              <input
                type="email"
                id="email"
                name="email"
                className="form-input"
                placeholder="nitish@example.com"
                autoComplete="username"
                required
                autoFocus
              />
            </div>
            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                type="password"
                id="password"
                name="password"
                className="form-input"
                placeholder="Your password"
                autoComplete="current-password"
                required
              />
            </div>
            <button type="submit" className="btn-submit" disabled={submitting}>
              Sign in
            </button>
          </form>
        </div>
      </div>
    </section>
  )
}
