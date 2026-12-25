import { Link } from 'react-router'

export default function NotFound() {
  return (
    <section className="terms-page">
      <title>Page not found — Spendly</title>
      <div className="terms-inner">
        <h1 className="terms-title">Page not found</h1>
        <p>
          <Link to="/">Back to the home page</Link>
        </p>
      </div>
    </section>
  )
}
