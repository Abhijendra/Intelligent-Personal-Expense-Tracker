import type { Upload } from '../../api/types'

export default function UploadHistory({ uploads }: { uploads: Upload[] }) {
  return (
    <div className="profile-card upload-history">
      <div className="profile-card-header">
        <div className="profile-section-title">Uploaded Statements</div>
      </div>
      {uploads.length > 0 ? (
        <div className="upload-history-scroll">
          <table className="expense-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Uploaded</th>
                <th className="amount-cell">Imported</th>
                <th className="amount-cell">Duplicates skipped</th>
              </tr>
            </thead>
            <tbody>
              {uploads.map((u) => (
                <tr key={u.id}>
                  <td>{u.filename}</td>
                  <td>{u.uploaded_at}</td>
                  <td className="amount-cell">{u.rows_inserted}</td>
                  <td className="amount-cell">{u.rows_skipped}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="txn-empty">No statements uploaded yet.</p>
      )}
    </div>
  )
}
