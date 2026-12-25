import { useCallback, useState } from 'react'
import VideoModal from '../components/VideoModal'

const SAMPLE_STATS = [
  { label: 'This month', value: '₹18,240', note: '+12% vs last', noteClass: 'stat-sub-danger' },
  { label: 'Budget left', value: '₹6,760', note: '43% remaining', noteClass: 'stat-sub-accent' },
  { label: 'Transactions', value: '34', note: 'this month', noteClass: '' },
]

const SAMPLE_BARS = [
  { label: 'Food', barClass: 'cat-bar-food', width: '74%' },
  { label: 'Travel', barClass: 'cat-bar-travel', width: '55%' },
  { label: 'Bills', barClass: 'cat-bar-bills', width: '43%' },
]

const FEATURES = [
  {
    icon: '₹',
    title: 'Log expenses instantly',
    body: 'Add any expense in seconds. Category, amount, date, description — all in one simple form.',
  },
  {
    icon: '◎',
    title: 'Understand your patterns',
    body: 'See exactly where your money goes with category breakdowns and monthly summaries.',
  },
  {
    icon: '◷',
    title: 'Filter by time period',
    body: 'View your spending for any date range — last week, last month, or a custom period.',
  },
]

export default function Landing() {
  const [videoOpen, setVideoOpen] = useState(false)
  const closeVideo = useCallback(() => setVideoOpen(false), [])

  return (
    <div className="landing-page">
      <title>Spendly — Track Every Rupee</title>

      <section className="hero">
        <div className="hero-inner">
          <div className="hero-badge">
            <span className="hero-badge-dot"></span>
            Free to use · No credit card needed
          </div>
          <h1 className="hero-title">
            Track every rupee.
            <br />
            <span className="hero-title-accent">Know where it goes.</span>
          </h1>
          <p className="hero-subtitle">
            Spendly helps you log expenses, spot patterns, and stay on budget — without the spreadsheet headache.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn-secondary" onClick={() => setVideoOpen(true)}>
              See how it works
            </button>
          </div>
        </div>
        <div className="hero-browser">
          <div className="browser-bar">
            <span className="browser-dot dot-red"></span>
            <span className="browser-dot dot-yellow"></span>
            <span className="browser-dot dot-green"></span>
          </div>
          <div className="browser-body">
            <div className="stat-cards">
              {SAMPLE_STATS.map((s) => (
                <div className="stat-card" key={s.label}>
                  <span className="stat-label">{s.label}</span>
                  <span className="stat-value">{s.value}</span>
                  <span className={`stat-sub ${s.noteClass}`}>{s.note}</span>
                </div>
              ))}
            </div>
            <div className="category-bars">
              {SAMPLE_BARS.map((b) => (
                <div className="cat-row" key={b.label}>
                  <span className="cat-label">{b.label}</span>
                  <div className="cat-track">
                    <div className={`cat-bar ${b.barClass}`} style={{ width: b.width }}></div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="features">
        <div className="features-inner">
          {FEATURES.map((f) => (
            <div className="feature-card" key={f.title}>
              <div className="feature-icon">{f.icon}</div>
              <h3 className="feature-title">{f.title}</h3>
              <p className="feature-body">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="cta-section">
        <div className="cta-inner">
          <h2 className="cta-title">Ready to take control?</h2>
          <p className="cta-body">Join thousands of people who track their expenses with Spendly.</p>
        </div>
      </section>

      {videoOpen && <VideoModal onClose={closeVideo} />}
    </div>
  )
}
