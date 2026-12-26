import { Link } from 'react-router'
import Brand from '../components/Brand'

export default function NotFound() {
  return (
    <main className="page empty not-found">
      <title>Page not found — Spendly</title>
      <Brand />
      <h1>We can’t find that page</h1>
      <p>The link may be old, or the address may have a typo.</p>
      <Link className="btn btn--primary" to="/">
        Go to the home page
      </Link>
    </main>
  )
}
