import { useState, type SubmitEvent } from 'react'
import { errorMessage, uploadStatement } from '../../api/client'
import { useToast } from '../../context/toast'

export default function UploadCard({ onUploaded }: { onUploaded: () => void }) {
  const showToast = useToast()
  const [progress, setProgress] = useState<number | null>(null) // null when not uploading
  const uploading = progress !== null

  async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const file = form.querySelector<HTMLInputElement>('#statement')?.files?.[0]
    if (!file) {
      showToast('Please upload a valid Excel file (.xls or .xlsx).', 'error')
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
      form.reset()
    }
  }

  return (
    <div className="upload-card">
      <form className="upload-form" onSubmit={handleSubmit}>
        <label className="form-label" htmlFor="statement">
          Import Bank Statement
        </label>
        <div className="upload-row">
          <input className="form-input" type="file" id="statement" accept=".xls,.xlsx" disabled={uploading} />
          <button className="btn-primary" type="submit" disabled={uploading}>
            Upload
          </button>
        </div>
        {uploading && (
          <progress className="upload-progress" value={progress} max={100} aria-label="Upload progress" />
        )}
      </form>
    </div>
  )
}
