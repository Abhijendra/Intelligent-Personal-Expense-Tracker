import { FileSpreadsheet, LoaderCircle, ShieldCheck } from 'lucide-react'
import { useState, type DragEvent } from 'react'
import { errorMessage, uploadStatement } from '../../api/client'
import { useToast } from '../../context/toast'

/** Drop a file or choose one; the import starts straight away. */
export default function StatementUpload({ onUploaded }: { onUploaded: () => void }) {
  const showToast = useToast()
  const [progress, setProgress] = useState<number | null>(null) // null when not uploading
  const [dragging, setDragging] = useState(false)
  const uploading = progress !== null

  async function upload(file: File | undefined) {
    if (!file || uploading) return
    if (!/\.xlsx?$/i.test(file.name)) {
      showToast('That isn’t an Excel file. Choose a .xls or .xlsx statement.', 'error')
      return
    }
    setProgress(0)
    try {
      const result = await uploadStatement(file, setProgress)
      showToast(result.message, 'success')
      onUploaded()
    } catch (error) {
      showToast(errorMessage(error), 'error')
    } finally {
      setProgress(null)
    }
  }

  function handleDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    void upload(e.dataTransfer.files[0])
  }

  return (
    <div
      className={`dropzone${dragging ? ' is-dragging' : ''}`}
      aria-busy={uploading}
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
    >
      {uploading ? (
        <>
          <LoaderCircle className="spin" size={32} strokeWidth={1.5} aria-hidden />
          <p className="dropzone-title" role="status">
            {progress < 100 ? 'Uploading your statement…' : 'Reading and sorting your transactions…'}
          </p>
          <progress value={progress} max={100} aria-label="Upload progress" />
        </>
      ) : (
        <>
          <FileSpreadsheet size={32} strokeWidth={1.5} aria-hidden />
          <p className="dropzone-title">Drop your bank statement here</p>
          <p>Excel files (.xls or .xlsx). Transactions you already have are skipped.</p>
          <label className="btn btn--primary">
            Choose a file
            <input
              className="visually-hidden"
              type="file"
              accept=".xls,.xlsx"
              aria-label="Import bank statement"
              onChange={(e) => {
                void upload(e.target.files?.[0])
                e.target.value = '' // lets the same file be chosen again
              }}
            />
          </label>
        </>
      )}
      <p className="dropzone-note">
        <ShieldCheck size={16} aria-hidden />
        The file is deleted as soon as it has been read.
      </p>
    </div>
  )
}
