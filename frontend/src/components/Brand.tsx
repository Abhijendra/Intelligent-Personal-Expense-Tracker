import { Link } from 'react-router'
import logo from '../assets/favicon.svg'

export default function Brand({ to = '/' }: { to?: string }) {
  return (
    <Link to={to} className="brand">
      <img src={logo} alt="" width={28} height={28} />
      <span className="brand-name">Spendly</span>
    </Link>
  )
}
