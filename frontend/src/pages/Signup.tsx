import { useState, type SubmitEvent } from 'react'
import { Link, Navigate } from 'react-router'
import { errorMessage } from '../api/client'
import Brand from '../components/Brand'
import PasswordInput from '../components/PasswordInput'
import { useAuth } from '../context/auth'

// The limits are the same as in app/api/auth.py
export default function Signup() {
  const { user, signUp } = useAuth()
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user === undefined) return null
  if (user) return <Navigate to="/overview" replace />

  async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setSubmitting(true)
    setError('')
    try {
      await signUp(String(form.get('name')), String(form.get('email')), String(form.get('password')))
    } catch (err) {
      setError(errorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <main className="login">
      <title>Create account — Spendly</title>
      <Brand />
      <div className="login-box">
        <h1>Create your account</h1>
        <p>Then add a bank statement to see where your money goes.</p>
        <form onSubmit={handleSubmit}>
          <label htmlFor="name">Name</label>
          <input className="input" id="name" name="name" autoComplete="name" maxLength={80} required autoFocus />
          <label htmlFor="email">Email address</label>
          <input className="input" type="email" id="email" name="email" autoComplete="username" maxLength={254} required />
          <label htmlFor="password">Password</label>
          <PasswordInput
            id="password"
            name="password"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            aria-describedby="password-hint"
            required
          />
          <p className="login-hint" id="password-hint">
            At least 8 characters
          </p>
          {error && (
            <p className="field-error" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="btn btn--primary btn--large" disabled={submitting}>
            {submitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>
        <p className="login-switch">
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </main>
  )
}
