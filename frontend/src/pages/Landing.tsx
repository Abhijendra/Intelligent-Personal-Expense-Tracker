import { FileUp, MousePointerClick, ShieldCheck, Tags, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import Brand from '../components/Brand'
import CategoryIcon from '../components/dashboard/CategoryIcon'
import { useAuth } from '../context/auth'
import { categoryLabel, formatMoney } from '../lib/format'
import { toneClass, type Tone } from '../lib/tones'

// Made-up figures for the picture of the app
const SAMPLE_MONTHS = [
  { month: 'Jan', value: 41200 },
  { month: 'Feb', value: 36800 },
  { month: 'Mar', value: 52400 },
  { month: 'Apr', value: 44900 },
  { month: 'May', value: 39600 },
  { month: 'Jun', value: 47300 },
  { month: 'Jul', value: 33900 },
  { month: 'Aug', value: 38420 },
]
const SAMPLE_CATEGORIES = [
  { name: 'food', value: 12480 },
  { name: 'home', value: 11000 },
  { name: 'transport', value: 8260 },
  { name: 'shopping', value: 6680 },
]

const FEATURES: { Icon: LucideIcon; tone: Tone; title: string; body: string }[] = [
  {
    Icon: FileUp,
    tone: 'indigo',
    title: 'Start with a file you already have',
    body: 'Download the Excel statement from your bank and drop it in. There is nothing to type.',
  },
  {
    Icon: Tags,
    tone: 'coral',
    title: 'Sorted for you',
    body: 'Each payment gets a category. Change any of them, and your choice is kept from then on.',
  },
  {
    Icon: MousePointerClick,
    tone: 'amber',
    title: 'Every number opens up',
    body: 'Go from the year to a month, to a day, to the payment itself, one click at a time.',
  },
  {
    Icon: ShieldCheck,
    tone: 'teal',
    title: 'Your statement isn’t kept',
    body: 'The file is deleted as soon as it has been read. Only the transactions are saved.',
  },
]

function ProductPicture() {
  const largest = Math.max(...SAMPLE_MONTHS.map((m) => m.value))
  return (
    <figure className="picture">
      <div className="picture-window" aria-hidden>
        <div className="picture-main">
          <span className="hero-label">Total spent in August</span>
          <span className="hero-total">{formatMoney(38420)}</span>
          <div className="picture-bars">
            {SAMPLE_MONTHS.map((m) => (
              <div key={m.month}>
                <span style={{ height: `calc((100% - 26px) * ${m.value / largest})` }} />
                {m.month}
              </div>
            ))}
          </div>
        </div>
        <ul className="picture-list">
          {SAMPLE_CATEGORIES.map((c) => (
            <li key={c.name}>
              <CategoryIcon name={c.name} />
              {categoryLabel(c.name)}
              <strong>{formatMoney(c.value)}</strong>
            </li>
          ))}
        </ul>
      </div>
      <figcaption>Spendly’s overview, shown with sample figures</figcaption>
    </figure>
  )
}

export default function Landing() {
  const { user } = useAuth()
  const action = user ? { to: '/overview', label: 'Open Spendly' } : { to: '/login', label: 'Sign in' }

  return (
    <div className="landing-page">
      <title>Spendly — See where your money goes</title>
      <header className="landing-nav">
        <Brand />
        <Link className="btn" to={action.to}>
          {action.label}
        </Link>
      </header>
      <main>
        <section className="landing-hero">
          <h1>See where your money goes</h1>
          <p>Drop in your bank statement. Spendly sorts every payment and shows you the whole picture.</p>
          <Link className="btn btn--primary btn--large" to={action.to}>
            {user ? 'Open your overview' : 'Sign in to start'}
          </Link>
          <ProductPicture />
        </section>
        <section className="features">
          {FEATURES.map(({ Icon, tone, title, body }) => (
            <div key={title}>
              <span className={`feature-icon ${toneClass(tone)}`} aria-hidden>
                <Icon size={24} strokeWidth={1.5} />
              </span>
              <h2>{title}</h2>
              <p>{body}</p>
            </div>
          ))}
        </section>
      </main>
      <footer className="landing-footer">
        <Brand />
        <p>Track every rupee. Own your finances.</p>
      </footer>
    </div>
  )
}
