import { FileSpreadsheet } from 'lucide-react'
import { useShell } from '../context/shell'
import StatementUpload from '../components/dashboard/StatementUpload'
import { plural } from '../lib/format'

const UPLOADED_AT = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' })

/** The server sends UTC as "2026-04-10 09:30:00"; this shows the viewer's own time. */
const uploadedAt = (text: string) => UPLOADED_AT.format(new Date(`${text.replace(' ', 'T')}Z`))

export default function Statements() {
  const { data, reload } = useShell()

  return (
    <div className="page page--narrow">
      <title>Statements — Spendly</title>
      <header className="page-header">
        <h1>Statements</h1>
      </header>
      <StatementUpload onUploaded={reload} />
      <section className="card">
        <header className="card-header">
          <h2>Imported statements</h2>
        </header>
        {data.uploads.length > 0 ? (
          <ul className="uploads">
            {data.uploads.map((u) => (
              <li className="upload" key={u.id}>
                <span className="category-icon" aria-hidden>
                  <FileSpreadsheet size={18} strokeWidth={1.75} />
                </span>
                <span className="txn-text">
                  <span className="txn-name" title={u.filename}>
                    {u.filename}
                  </span>
                  <span className="txn-detail">{uploadedAt(u.uploaded_at)}</span>
                </span>
                <span className="upload-count">
                  {plural(u.rows_inserted, 'transaction')} added
                  {u.rows_skipped > 0 && <small>{plural(u.rows_skipped, 'duplicate')} skipped</small>}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="card-empty">Statements you import will be listed here.</p>
        )}
      </section>
    </div>
  )
}
